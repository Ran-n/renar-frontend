/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:28.086679
+ Revised: 	2026/12/25 14:19:28.086679
*/

//! Whether a setup started earlier is still at work, told from its process id in a file.

use std::path::Path;
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use windows_sys::Win32::Foundation::{
    CloseHandle, ERROR_ACCESS_DENIED, FILETIME, HANDLE, WAIT_TIMEOUT,
};
use windows_sys::Win32::System::Threading::{
    GetProcessTimes, OpenProcess, PROCESS_QUERY_LIMITED_INFORMATION, WaitForSingleObject,
};

/// The right to wait for a process.
const SYNCHRONIZE: u32 = 0x0010_0000;
/// Windows counts 100 ns steps from 1601: the Unix epoch is this many of them later.
const UNIX_EPOCH_STEPS: u64 = 116_444_736_000_000_000;
/// The file's time and the process's start are read from different clocks.
const SLACK: Duration = Duration::from_secs(5);
/// How long a process nobody may look at is taken for the setup: longer than one takes.
const HIDDEN_FOR: Duration = Duration::from_mins(10);

/// Whether process `pid` runs and began before `file`, which holds its id, was written: a later one only got the same
/// number.
pub(super) fn runs_since(pid: u32, file: &Path) -> bool {
    match std::fs::metadata(file).and_then(|meta| meta.modified()) {
        Ok(written) => is_running(pid, written),
        Err(error) => {
            tracing::warn!(%error, "a setup's process file has no time");
            false
        }
    }
}

#[expect(
    unsafe_code,
    reason = "opens, asks and closes one process handle: the standard library can't look at another's process"
)]
fn is_running(pid: u32, written: SystemTime) -> bool {
    // SAFETY: a plain call; the handle is checked, and closed below
    let process = unsafe { OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE, 0, pid) };
    if process.is_null() {
        let denied = ERROR_ACCESS_DENIED.cast_signed();
        return std::io::Error::last_os_error().raw_os_error() == Some(denied)
            && may_be_hidden(written);
    }
    // SAFETY: the handle is open, with the right to wait
    let alive = unsafe { WaitForSingleObject(process, 0) } == WAIT_TIMEOUT;
    let began = alive.then(|| began_at(process)).flatten();
    // SAFETY: the handle is closed once, here
    unsafe { CloseHandle(process) };
    began.is_some_and(|began| began <= written + SLACK)
}

fn may_be_hidden(written: SystemTime) -> bool {
    SystemTime::now()
        .duration_since(written)
        .is_ok_and(|age| age < HIDDEN_FOR)
}

#[expect(unsafe_code, reason = "GetProcessTimes fills four structures of ours")]
fn began_at(process: HANDLE) -> Option<SystemTime> {
    let zero = FILETIME {
        dwLowDateTime: 0,
        dwHighDateTime: 0,
    };
    let (mut began, mut ended, mut kernel, mut user) = (zero, zero, zero, zero);
    // SAFETY: the handle is open, and the four structures outlive the call
    let read = unsafe {
        GetProcessTimes(
            process,
            &raw mut began,
            &raw mut ended,
            &raw mut kernel,
            &raw mut user,
        )
    };
    if read == 0 {
        return None;
    }
    let steps = (u64::from(began.dwHighDateTime) << 32) | u64::from(began.dwLowDateTime);
    let since_epoch = steps.checked_sub(UNIX_EPOCH_STEPS)?;
    Some(UNIX_EPOCH + Duration::from_nanos(since_epoch.saturating_mul(100)))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_process_runs_since_a_time_only_when_it_began_before_it() {
        let (me, now) = (std::process::id(), SystemTime::now());
        assert!(is_running(me, now));
        assert!(!is_running(me, now - Duration::from_hours(24 * 365)));
    }

    #[test]
    fn a_process_nobody_may_look_at_is_the_setup_only_for_a_while() {
        let now = SystemTime::now();
        assert!(may_be_hidden(now - Duration::from_mins(1)));
        assert!(!may_be_hidden(now - Duration::from_hours(1)));
    }
}
