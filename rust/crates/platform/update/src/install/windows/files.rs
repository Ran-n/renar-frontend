/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:27.796437
+ Revised: 	2026/12/25 14:19:27.796437
*/

//! The few file operations an update needs: nothing it writes or reads as an administrator goes through a link.

use std::ffi::OsStr;
use std::fs::{File, Metadata, OpenOptions};
use std::io::{self, Read};
use std::os::windows::ffi::OsStrExt;
use std::os::windows::fs::{MetadataExt, OpenOptionsExt};
use std::path::{Path, PathBuf};

use windows_sys::Win32::Storage::FileSystem::{
    FILE_ATTRIBUTE_REPARSE_POINT, FILE_FLAG_BACKUP_SEMANTICS, FILE_FLAG_OPEN_REPARSE_POINT,
    MOVEFILE_DELAY_UNTIL_REBOOT, MoveFileExW,
};

/// `text` as Windows takes it: UTF-16 with a zero at its end.
pub(super) fn wide(text: impl AsRef<OsStr>) -> Vec<u16> {
    text.as_ref().encode_wide().chain(Some(0)).collect()
}

/// `<path><ending>`, in the same folder.
pub(super) fn beside(path: &Path, ending: &str) -> PathBuf {
    let mut name = path.as_os_str().to_owned();
    name.push(ending);
    PathBuf::from(name)
}

/// Deletes the file at `path`; one that isn't there is fine.
pub(super) fn remove(path: &Path) -> io::Result<()> {
    match std::fs::remove_file(path) {
        Err(error) if error.kind() != io::ErrorKind::NotFound => Err(error),
        _ => Ok(()),
    }
}

/// [`remove`] for a file whose stay does no harm: a failure is only logged.
pub(super) fn discard(path: &Path) {
    if let Err(error) = remove(path) {
        tracing::warn!(%error, "a file of the update couldn't be deleted");
    }
}

/// A new file at `path` with `bytes`, on the disk when this returns. What stood there, a link too, is deleted first
/// and never written through.
pub(super) fn write_fresh(path: &Path, bytes: &[u8]) -> io::Result<()> {
    remove(path)?;
    let mut file = OpenOptions::new().write(true).create_new(true).open(path)?;
    io::Write::write_all(&mut file, bytes)?;
    file.sync_all()
}

/// The bytes of the plain file at `path`, at most `limit` of them. A link, a folder or a longer file is refused.
pub(super) fn read_plain(path: &Path, limit: u64) -> io::Result<Vec<u8>> {
    let file = open_itself(path)?;
    let meta = file.metadata()?;
    if !meta.is_file() || is_link(&meta) {
        return Err(io::Error::other("a link, or something other than a file"));
    }
    let mut bytes = Vec::new();
    // never past the limit, whatever its size said: a file can grow while it is read
    file.take(limit + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > limit {
        return Err(io::Error::other("the file is too large"));
    }
    Ok(bytes)
}

/// Whether `folder` is a folder of its own, not a link to another.
pub(super) fn is_plain_folder(folder: &Path) -> io::Result<bool> {
    let meta = std::fs::symlink_metadata(folder)?;
    Ok(meta.is_dir() && !is_link(&meta))
}

/// Opens what stands at `path` itself: a link is opened as a link, and a folder too, to be refused for what it is.
fn open_itself(path: &Path) -> io::Result<File> {
    OpenOptions::new()
        .read(true)
        .custom_flags(FILE_FLAG_OPEN_REPARSE_POINT | FILE_FLAG_BACKUP_SEMANTICS)
        .open(path)
}

/// A symbolic link, a junction or another reparse point.
fn is_link(meta: &Metadata) -> bool {
    meta.file_attributes() & FILE_ATTRIBUTE_REPARSE_POINT != 0
}

/// Has Windows delete `path` at its next start: a program that runs can't be deleted before. Only an administrator
/// may ask for it.
#[expect(
    unsafe_code,
    reason = "MoveFileExW is the only way to have a file deleted at the next start"
)]
pub(super) fn delete_at_restart(path: &Path) -> io::Result<()> {
    let path = wide(path);
    // SAFETY: the path ends in a zero and outlives the call; no new name means "delete"
    let planned =
        unsafe { MoveFileExW(path.as_ptr(), std::ptr::null(), MOVEFILE_DELAY_UNTIL_REBOOT) };
    if planned == 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_file_in_the_way_is_replaced_and_never_written_through() {
        let folder = tempfile::tempdir().expect("a scratch folder");
        let (target, link) = (folder.path().join("target"), folder.path().join("link"));
        std::fs::write(&target, b"keep").expect("written");
        std::fs::hard_link(&target, &link).expect("linked");
        write_fresh(&link, b"new").expect("written");
        assert_eq!(std::fs::read(&target).expect("read"), b"keep");
        assert_eq!(std::fs::read(&link).expect("read"), b"new");
    }

    #[test]
    fn only_a_plain_file_within_the_limit_is_read() {
        let folder = tempfile::tempdir().expect("a scratch folder");
        let file = folder.path().join("file");
        std::fs::write(&file, b"12345").expect("written");
        assert_eq!(read_plain(&file, 5).expect("read"), b"12345");
        assert!(read_plain(&file, 4).is_err(), "too large");
        assert!(read_plain(folder.path(), 5).is_err(), "a folder");
        assert!(is_plain_folder(folder.path()).expect("there"));
        assert!(!is_plain_folder(&file).expect("there"));
    }
}
