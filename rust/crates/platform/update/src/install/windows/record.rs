/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:28.131658
+ Revised: 	2026/12/25 14:19:28.131658
*/

//! Which copy of Renar this is on Windows: one the setup installed, for this user or for everybody, or a portable one.
//! The installer's own record, which Windows' list of apps shows, tells.

use std::ffi::OsString;
use std::os::windows::ffi::OsStringExt;
use std::path::{Path, PathBuf};

use windows_sys::Win32::Foundation::{ERROR_FILE_NOT_FOUND, ERROR_SUCCESS};
use windows_sys::Win32::System::Registry::{
    HKEY, HKEY_CURRENT_USER, HKEY_LOCAL_MACHINE, RRF_RT_REG_SZ, RegGetValueW,
};

use super::files::wide;

/// The installer's id (`AppId` in packaging/windows/renar.iss). It never changes: Windows matches every update on it.
pub const APP_ID: &str = "{D868CDEB-7897-4AEE-BAB9-C6BE332F943F}";
const UNINSTALL: &str = r"Software\Microsoft\Windows\CurrentVersion\Uninstall";
/// The longest folder read, in UTF-16 units.
const LONGEST: usize = 1024;

/// Whom the setup installed a copy for.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum InstalledFor {
    /// The user it runs as.
    OneUser,
    /// Everybody on the computer: only an administrator may change it.
    AllUsers,
}

/// The folder this program is in.
pub(super) fn home() -> Option<PathBuf> {
    let program = std::env::current_exe()
        .inspect_err(|error| tracing::warn!(%error, "the program's own place is unknown"))
        .ok()?;
    program.parent().map(Path::to_owned)
}

/// Whom this copy is installed for, or `None` for a portable one.
#[must_use]
pub fn this_copy() -> Option<InstalledFor> {
    let (own, shared) = (
        recorded_folder(HKEY_CURRENT_USER),
        recorded_folder(HKEY_LOCAL_MACHINE),
    );
    installed_for(&home()?, own.as_deref(), shared.as_deref())
}

/// Whom the copy in `home` is installed for, when this user's record names the folder `own` and the computer's names
/// `shared`.
fn installed_for(home: &Path, own: Option<&Path>, shared: Option<&Path>) -> Option<InstalledFor> {
    let is_home = |folder: Option<&Path>| folder.is_some_and(|folder| same_folder(folder, home));
    if is_home(shared) {
        return Some(InstalledFor::AllUsers);
    }
    is_home(own).then_some(InstalledFor::OneUser)
}

/// Whether two paths name one folder, as Windows compares them: without case or separators at the end.
pub(super) fn same_folder(one: &Path, other: &Path) -> bool {
    let plain = |path: &Path| {
        let text = path.to_string_lossy().replace('/', r"\").to_lowercase();
        text.trim_end_matches('\\').to_owned()
    };
    plain(one) == plain(other)
}

/// The folder the installer's record under `hive` names, if there is one.
fn recorded_folder(hive: HKEY) -> Option<PathBuf> {
    let (key, name) = (
        wide(format!(r"{UNINSTALL}\{APP_ID}_is1")),
        wide("InstallLocation"),
    );
    let mut text = [0u16; LONGEST];
    let mut size = u32::try_from(size_of_val(&text)).ok()?;
    #[expect(
        unsafe_code,
        reason = "RegGetValueW reads one text into a buffer whose size it is told"
    )]
    // SAFETY: both names end in a zero, and `size` is the buffer's size in bytes
    let status = unsafe {
        RegGetValueW(
            hive,
            key.as_ptr(),
            name.as_ptr(),
            RRF_RT_REG_SZ,
            std::ptr::null_mut(),
            text.as_mut_ptr().cast(),
            &raw mut size,
        )
    };
    if status != ERROR_SUCCESS {
        if status != ERROR_FILE_NOT_FOUND {
            tracing::warn!(status, "an installed-app record couldn't be read");
        }
        return None;
    }
    let end = text.iter().position(|unit| *unit == 0).unwrap_or(LONGEST);
    (end > 0).then(|| PathBuf::from(OsString::from_wide(&text[..end])))
}

#[cfg(test)]
mod tests {
    use super::*;

    const HOME: &str = r"C:\Program Files\Renar";

    #[test]
    fn the_record_that_names_this_folder_says_whose_copy_it_is() {
        let home = Path::new(HOME);
        let (same, other) = (
            Path::new(r"c:\program files\renar\"),
            Path::new(r"D:\Renar"),
        );
        let whose = |own, shared| installed_for(home, own, shared);
        assert_eq!(whose(None, Some(same)), Some(InstalledFor::AllUsers));
        assert_eq!(whose(Some(same), None), Some(InstalledFor::OneUser));
        assert_eq!(whose(Some(same), Some(other)), Some(InstalledFor::OneUser));
        assert_eq!(whose(Some(other), Some(other)), None, "a portable copy");
        assert_eq!(whose(None, None), None);
    }

    #[test]
    fn the_id_is_the_installers() {
        let script = include_str!(concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/../../../packaging/windows/renar.iss"
        ));
        assert!(script.contains(&format!("AppId={{{APP_ID}")));
    }
}
