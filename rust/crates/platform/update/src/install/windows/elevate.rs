/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:27.737358
+ Revised: 	2026/12/25 14:19:27.737358
*/

//! Running a program with administrator rights: Windows asks the user first.

use std::io;
use std::path::Path;

use windows_sys::Win32::Foundation::{CloseHandle, HANDLE, WAIT_OBJECT_0};
use windows_sys::Win32::System::Threading::{GetExitCodeProcess, INFINITE, WaitForSingleObject};
use windows_sys::Win32::UI::Shell::{
    SEE_MASK_FLAG_NO_UI, SEE_MASK_NOCLOSEPROCESS, SHELLEXECUTEINFOW, ShellExecuteExW,
};

use super::files::wide;

/// Windows' `SW_HIDE`: the helper has no window to show.
const HIDDEN: i32 = 0;

/// Runs a program with `parameters` as an administrator, waits for it and answers its exit code. [`run`] is the real
/// one; the tests' start nothing.
pub(super) type Elevate = fn(&Path, &str) -> io::Result<u32>;

/// Runs `program` with `parameters` as an administrator and waits for its exit code. A user who says no to Windows'
/// question is the error `ERROR_CANCELLED`. The wait has no end of its own: there is no moment at which leaving a
/// helper that may still start the setup is safe.
pub(super) fn run(program: &Path, parameters: &str) -> io::Result<u32> {
    let process = open(program, parameters)?;
    let code = exit_code(process);
    #[expect(unsafe_code, reason = "closes the handle ShellExecuteExW gave")]
    // SAFETY: the handle is closed once, here, after its last use
    unsafe {
        CloseHandle(process)
    };
    code
}

#[expect(
    unsafe_code,
    reason = "ShellExecuteExW with the verb runas is Windows' way to ask for administrator rights"
)]
fn open(program: &Path, parameters: &str) -> io::Result<HANDLE> {
    let (verb, file, parameters) = (wide("runas"), wide(program), wide(parameters));
    let mut info = SHELLEXECUTEINFOW {
        cbSize: u32::try_from(size_of::<SHELLEXECUTEINFOW>()).unwrap_or(0),
        // a failure is the app's to tell, never a box of Windows' own; the question still shows
        fMask: SEE_MASK_NOCLOSEPROCESS | SEE_MASK_FLAG_NO_UI,
        lpVerb: verb.as_ptr(),
        lpFile: file.as_ptr(),
        lpParameters: parameters.as_ptr(),
        nShow: HIDDEN,
        ..Default::default()
    };
    // SAFETY: the structure is filled in as the call asks, and its texts outlive it
    if unsafe { ShellExecuteExW(&raw mut info) } == 0 {
        return Err(io::Error::last_os_error());
    }
    if info.hProcess.is_null() {
        return Err(io::Error::other(
            "the administrator's run gave no process to wait for",
        ));
    }
    Ok(info.hProcess)
}

#[expect(unsafe_code, reason = "waits for a process and reads its exit code")]
fn exit_code(process: HANDLE) -> io::Result<u32> {
    // SAFETY: the handle is open
    if unsafe { WaitForSingleObject(process, INFINITE) } != WAIT_OBJECT_0 {
        return Err(io::Error::last_os_error());
    }
    let mut code = 0;
    // SAFETY: the handle is open, and `code` outlives the call
    if unsafe { GetExitCodeProcess(process, &raw mut code) } == 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(code)
}
