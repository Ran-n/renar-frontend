/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:57:08.054880
+ Revised: 	2026/12/25 13:57:08.054880
*/

//! Putting a copy of a file where the person chose, whole or not at all.

use std::ffi::OsString;
use std::fs::{self, File, OpenOptions};
use std::io;
use std::path::{Path, PathBuf};

/// How many names are tried for the unfinished copy.
const NAMES: u32 = 100;

/// Copies `file` to `target` through an unfinished copy beside it: when it can't be finished (a full disk), the file the
/// person chose to replace stays as it was.
pub fn copy(file: &Path, target: &Path) -> io::Result<()> {
    let mut from = File::open(file)?;
    let (half, mut to) = unfinished(target)?;
    let copied = io::copy(&mut from, &mut to).and_then(|_| to.sync_all());
    drop(to);
    copied
        .and_then(|()| fs::rename(&half, target))
        .inspect_err(|_| {
            if let Err(error) = fs::remove_file(&half) {
                tracing::warn!(%error, "an unfinished copy is left behind");
            }
        })
}

/// A new file beside `target`, under a name nothing has yet: one the person already has is never touched.
fn unfinished(target: &Path) -> io::Result<(PathBuf, File)> {
    for number in 0..NAMES {
        let mut name = OsString::from(target);
        name.push(format!(".{}-{number}.part", std::process::id()));
        match OpenOptions::new().write(true).create_new(true).open(&name) {
            Err(error) if error.kind() == io::ErrorKind::AlreadyExists => {}
            opened => return opened.map(|file| (name.into(), file)),
        }
    }
    Err(io::ErrorKind::AlreadyExists.into())
}

#[cfg(test)]
mod tests {
    use std::fs;

    use super::copy;

    #[test]
    fn a_copy_replaces_the_old_file_and_leaves_nothing_else() {
        let folder = tempfile::tempdir().expect("a folder");
        let [from, to] = ["0", "Mar.json"].map(|name| folder.path().join(name));
        fs::write(&from, b"new").expect("written");
        fs::write(&to, b"old").expect("written");
        copy(&from, &to).expect("copied");
        assert_eq!(fs::read(&to).expect("read"), b"new");
        assert_eq!(fs::read_dir(folder.path()).expect("listed").count(), 2);
    }

    #[test]
    fn a_copy_that_can_t_be_finished_leaves_nothing_behind() {
        let folder = tempfile::tempdir().expect("a folder");
        let [from, to] = ["0", "taken"].map(|name| folder.path().join(name));
        fs::write(&from, b"new").expect("written");
        fs::create_dir(&to).expect("a folder where the file goes");
        assert!(copy(&from, &to).is_err());
        assert_eq!(fs::read_dir(folder.path()).expect("listed").count(), 2);
    }
}
