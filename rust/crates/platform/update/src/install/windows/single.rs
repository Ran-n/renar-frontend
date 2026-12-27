/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 20:18:01.580322
+ Revised: 	2026/12/27 23:00:18.784618
*/

//! One open copy for each person: two would write over each other's settings, and the one left open would stop an
//! update of the other. A second start brings the first one's window forward and ends.

use std::io;
use std::time::{Duration, Instant};

use windows_sys::Win32::Foundation::{CloseHandle, ERROR_ACCESS_DENIED, ERROR_ALREADY_EXISTS};
use windows_sys::Win32::System::Threading::CreateMutexW;
use windows_sys::Win32::UI::WindowsAndMessaging::{
    FindWindowW, IsIconic, IsWindowVisible, SW_RESTORE, SetForegroundWindow, ShowWindow,
};

use super::files::wide;

/// The class of every window the app's toolkit (tao) makes.
const CLASS: &str = "Window Class";
/// How long a copy that is closing, or opening and without a window yet, is waited for.
const PATIENCE: Duration = Duration::from_secs(5);
const PAUSE: Duration = Duration::from_millis(100);

/// Whether this copy may open: no other one with windows called `title` is open in this session. If one is, its window
/// comes forward. One that keeps the place without ever showing a window doesn't keep the person out of the app.
pub fn may_open(title: &str) -> bool {
    let started = Instant::now();
    loop {
        match take(&format!("renar-open:{title}")) {
            Ok(true) => return true,
            Ok(false) => {}
            Err(error) => {
                tracing::warn!(%error, "it isn't known whether Renar is open already");
                return true;
            }
        }
        if show(title) {
            return false;
        }
        if started.elapsed() > PATIENCE {
            tracing::warn!("another copy is open without a window: opening beside it");
            return true;
        }
        std::thread::sleep(PAUSE);
    }
}

/// Takes the mutex `name` until the process ends; false when another process has it. One that runs as an administrator
/// keeps this one from even looking at it.
#[expect(
    unsafe_code,
    reason = "a named mutex: the standard library has none between processes"
)]
fn take(name: &str) -> io::Result<bool> {
    let name = wide(name);
    // SAFETY: the name ends in a zero and outlives the call; no attributes are given
    let mutex = unsafe { CreateMutexW(std::ptr::null(), 0, name.as_ptr()) };
    let error = io::Error::last_os_error();
    if mutex.is_null() {
        let denied = error.raw_os_error() == Some(ERROR_ACCESS_DENIED.cast_signed());
        return if denied { Ok(false) } else { Err(error) };
    }
    if error.raw_os_error() == Some(ERROR_ALREADY_EXISTS.cast_signed()) {
        // SAFETY: the handle came from the call above, and nothing uses it after this
        unsafe { CloseHandle(mutex) };
        return Ok(false);
    }
    // the handle is kept on purpose: Windows closes it when the process ends
    Ok(true)
}

/// Brings the window called `title` forward, out of the taskbar too; false when there is none to be seen: a copy that is
/// closing hides its own while it saves.
#[expect(
    unsafe_code,
    reason = "another process's window: only Windows can reach it"
)]
fn show(title: &str) -> bool {
    let (class, title) = (wide(CLASS), wide(title));
    // SAFETY: both texts end in a zero and outlive the call
    let window = unsafe { FindWindowW(class.as_ptr(), title.as_ptr()) };
    // SAFETY: a plain question; one that closed meanwhile isn't visible
    if window.is_null() || unsafe { IsWindowVisible(window) } == 0 {
        return false;
    }
    // SAFETY: a window that closed meanwhile only makes these calls fail
    unsafe {
        if IsIconic(window) != 0 {
            ShowWindow(window, SW_RESTORE);
        }
        SetForegroundWindow(window);
    }
    true
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_place_is_taken_once_and_free_again_for_nobody_until_the_end() {
        let name = format!("renar-test-open-{}", std::process::id());
        assert!(take(&name).expect("the first"));
        assert!(!take(&name).expect("the second"));
        assert!(!take(&name).expect("the third"));
    }

    /// To anybody but an administrator the mark only shows that it is there, as an administrator's place does.
    #[test]
    fn a_place_that_may_not_be_looked_at_is_taken() {
        let name = format!("renar-test-closed-{}", std::process::id());
        super::super::mark::create(&name).expect("made");
        assert!(!take(&name).expect("an answer"));
    }

    #[test]
    fn a_window_that_is_not_there_is_not_shown() {
        assert!(!show("renar-test: no window is called this"));
    }
}
