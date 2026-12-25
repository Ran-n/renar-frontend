/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:57:08.109893
+ Revised: 	2026/12/25 13:57:08.109893
*/

//! The files on their way to another app. It may read one long after the sheet closed, so each stays an hour.

use std::path::{Path, PathBuf};
use std::time::{Duration, SystemTime, UNIX_EPOCH};
use std::{fs, io};

use crate::File;

/// Long enough for any app to have read it.
const KEPT: Duration = Duration::from_hours(1);

/// Writes `file` under `folder`, in a folder of its own so that it keeps its name, and deletes the old ones.
pub fn keep(folder: &Path, file: &File) -> io::Result<PathBuf> {
    let now = SystemTime::now();
    fs::create_dir_all(folder)?;
    clear(folder, now);
    let number = now.duration_since(UNIX_EPOCH).unwrap_or_default();
    let own = folder.join(number.as_nanos().to_string());
    fs::create_dir_all(&own)?;
    let path = own.join(&file.name);
    fs::write(&path, &file.bytes)?;
    Ok(path)
}

/// Deletes what has been in `folder` for longer than [`KEPT`] at `now`.
fn clear(folder: &Path, now: SystemTime) {
    let entries = match fs::read_dir(folder) {
        Ok(entries) => entries,
        Err(error) => return tracing::warn!(%error, "the shared files can't be listed"),
    };
    for entry in entries.flatten() {
        let made = entry.metadata().and_then(|about| about.modified());
        let age = made.map(|made| now.duration_since(made).unwrap_or_default());
        if age.is_ok_and(|age| age <= KEPT) {
            continue;
        }
        if let Err(error) = fs::remove_dir_all(entry.path()) {
            tracing::warn!(%error, "an old shared file couldn't be deleted");
        }
    }
}

#[cfg(test)]
mod tests {
    use std::fs;
    use std::time::{Duration, SystemTime};

    use super::{KEPT, clear, keep};
    use crate::File;

    #[test]
    fn a_shared_file_keeps_its_name_and_goes_after_an_hour() {
        let folder = tempfile::tempdir().expect("a folder");
        let file = File {
            name: "renar-title.png".into(),
            bytes: b"card".to_vec(),
        };
        let [one, two] = [(), ()].map(|()| keep(folder.path(), &file).expect("written"));
        assert!(one != two && one.ends_with("renar-title.png"));
        assert_eq!(fs::read(&one).expect("read"), b"card");
        clear(folder.path(), SystemTime::now());
        assert!(one.exists() && two.exists());
        clear(
            folder.path(),
            SystemTime::now() + KEPT + Duration::from_mins(1),
        );
        assert_eq!(fs::read_dir(folder.path()).expect("listed").count(), 0);
    }
}
