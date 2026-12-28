/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 00:34:53.736259
+ Revised: 	2026/12/28 04:18:27.146783
*/

//! What stands in for Windows' own dialogs, share sheet and clipboard while a test runs a debug build
//! (`renar_platform_vault::rehearsal`): they would open on the person's screen, and their clipboard isn't the test's.
//! In the run's folder, `pick` holds the file that gets picked, `saved` and `shared` what went out, and `clipboard.txt`
//! what was copied.

use std::fs;
use std::io;
use std::path::{Path, PathBuf};

use crate::Shared;

/// The file waiting in `pick`, if the dialog would list it; without one the person closed the dialog.
pub fn picked(run: &Path, extensions: &[&str]) -> Option<PathBuf> {
    let waiting = fs::read_dir(run.join("pick")).ok()?;
    let mut paths = waiting.filter_map(|file| Some(file.ok()?.path()));
    paths.find(|path| {
        let extension = path.extension().and_then(|text| text.to_str());
        extensions.is_empty() || extension.is_some_and(|one| extensions.contains(&one))
    })
}

/// Where the file called `name` is saved.
pub fn target(run: &Path, name: &str) -> io::Result<PathBuf> {
    let folder = run.join("saved");
    fs::create_dir_all(&folder)?;
    Ok(folder.join(name))
}

pub fn share(run: &Path, shared: &Shared) -> io::Result<()> {
    let folder = run.join("shared");
    fs::create_dir_all(&folder)?;
    if let Some(file) = &shared.file {
        fs::write(folder.join(&file.name), &file.bytes)?;
    }
    if let Some(text) = &shared.text {
        fs::write(folder.join("words.txt"), text)?;
    }
    Ok(())
}

pub fn copied(run: &Path) -> Option<String> {
    fs::read_to_string(run.join("clipboard.txt")).ok()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_a_file_the_dialog_would_list_is_picked() {
        let run = tempfile::tempdir().expect("a folder");
        assert_eq!(picked(run.path(), &["png"]), None);
        let folder = run.path().join("pick");
        fs::create_dir(&folder).expect("made");
        fs::write(folder.join("face.png"), b"1").expect("written");
        assert_eq!(picked(run.path(), &["7z"]), None);
        assert_eq!(picked(run.path(), &["png"]), Some(folder.join("face.png")));
        assert_eq!(picked(run.path(), &[]), Some(folder.join("face.png")));
    }
}
