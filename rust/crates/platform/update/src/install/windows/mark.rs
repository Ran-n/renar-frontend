/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:27.946161
+ Revised: 	2026/12/27 23:00:18.674153
*/

//! The mark of a running copy: named mutexes the installer looks for (`MarkName` in packaging/windows/update.iss). An
//! update waits until the closing copy lets go of it, and the uninstaller asks for a running copy to be closed. It is
//! named after the copy's folder, so a copy elsewhere never holds an install up. Keeping Renar open only
//! once is `single`'s.

use std::io;
use std::path::Path;

use windows_sys::Win32::Foundation::LocalFree;
use windows_sys::Win32::Security::Authorization::{
    ConvertStringSecurityDescriptorToSecurityDescriptorW, SDDL_REVISION_1,
};
use windows_sys::Win32::Security::SECURITY_ATTRIBUTES;
use windows_sys::Win32::System::Threading::CreateMutexExW;

use super::files::wide;
use super::record::home;

/// The right to see that a mark exists.
const SYNCHRONIZE: u32 = 0x0010_0000;
/// Everybody may see a mark; administrators and the system may do anything with it.
const EVERYBODY_SEES: &str = "D:(A;;0x100000;;;WD)(A;;GA;;;BA)(A;;GA;;;SY)";

/// Marks this copy as running until the process ends, in its own session and for the whole computer (`Global\`): a
/// copy for all users may be open in another person's session. A mark that can't be held is logged, and the app runs on.
pub fn hold() {
    let Some(home) = home() else {
        return;
    };
    let name = mark_name(&home);
    for name in [format!(r"Global\{name}"), name] {
        // the handle is kept on purpose: Windows closes it when the process ends, and the mark goes with it
        if let Err(error) = create(&name) {
            tracing::warn!(%error, "a running mark couldn't be held: the installer may not see this copy");
        }
    }
}

/// The mark of a copy in `home`, as the installer builds it: lowercase A to Z, `/` for `\` (a mutex's name can't hold
/// one) and `;` for `,` (the installer's check takes a list with commas).
fn mark_name(home: &Path) -> String {
    let path = home
        .to_string_lossy()
        .to_ascii_lowercase()
        .replace('\\', "/")
        .replace(',', ";");
    format!("renar-running:{}", path.trim_end_matches('/'))
}

/// Creates the mutex `name`, or opens another copy's; its handle stays open.
#[expect(
    unsafe_code,
    reason = "a named mutex open to every session: the standard library has none"
)]
pub(super) fn create(name: &str) -> io::Result<()> {
    let (name, rights) = (wide(name), wide(EVERYBODY_SEES));
    let mut descriptor = std::ptr::null_mut();
    // SAFETY: the text ends in a zero; the block the call allocates is freed below
    let read = unsafe {
        ConvertStringSecurityDescriptorToSecurityDescriptorW(
            rights.as_ptr(),
            SDDL_REVISION_1,
            &raw mut descriptor,
            std::ptr::null_mut(),
        )
    };
    if read == 0 {
        return Err(io::Error::last_os_error());
    }
    let attributes = SECURITY_ATTRIBUTES {
        nLength: u32::try_from(size_of::<SECURITY_ATTRIBUTES>()).unwrap_or(0),
        lpSecurityDescriptor: descriptor,
        bInheritHandle: 0,
    };
    // SAFETY: the attributes, their descriptor and the name outlive the call
    let mutex = unsafe { CreateMutexExW(&raw const attributes, name.as_ptr(), 0, SYNCHRONIZE) };
    let error = io::Error::last_os_error();
    // SAFETY: the block came from the first call, and nothing uses it after this
    unsafe { LocalFree(descriptor) };
    if mutex.is_null() { Err(error) } else { Ok(()) }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_folder_names_its_mark_as_the_installer_does() {
        let name = |folder: &str| mark_name(Path::new(folder));
        assert_eq!(
            name(r"C:\Program Files\Renar"),
            "renar-running:c:/program files/renar"
        );
        assert_eq!(name(r"D:\Ünïcode\"), "renar-running:d:/Ünïcode");
        assert_eq!(name(r"E:\Smith, Ada\r"), "renar-running:e:/smith; ada/r");
        let code = include_str!(concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/../../../packaging/windows/update.iss"
        ));
        assert!(code.contains("'renar-running:' + Path"));
    }

    #[test]
    fn two_copies_hold_one_mark() {
        let name = format!(r"Global\renar-test-{}", std::process::id());
        create(&name).expect("the first copy's");
        create(&name).expect("the second copy's");
    }
}
