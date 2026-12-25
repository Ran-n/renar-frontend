/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:42:17.307051
+ Revised: 	2026/12/24 23:42:17.307051
*/

//! Files by what they are of, the oldest given up first.

use std::fs::{self, DirEntry};
use std::io;
use std::path::PathBuf;
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::{Duration, SystemTime};

/// A half-written file this old belongs to a write that died.
const DEAD: Duration = Duration::from_mins(10);
const HALF: &str = "half";

pub struct Folder {
    place: PathBuf,
    /// Tells writes of the same picture apart.
    writes: AtomicU64,
}

struct Kept {
    path: PathBuf,
    size: u64,
    written: SystemTime,
}

impl Folder {
    pub const fn new(place: PathBuf) -> Self {
        Self {
            place,
            writes: AtomicU64::new(0),
        }
    }

    fn file(&self, name: &str) -> PathBuf {
        self.place
            .join(blake3::hash(name.as_bytes()).to_hex().as_str())
    }

    pub fn load(&self, name: &str) -> Option<Vec<u8>> {
        match fs::read(self.file(name)) {
            Ok(bytes) => Some(bytes),
            Err(error) if error.kind() == io::ErrorKind::NotFound => None,
            Err(error) => {
                tracing::warn!(%error, "a kept picture can't be read");
                None
            }
        }
    }

    /// Writes to a file of its own first: nobody ever reads half a picture.
    pub fn save(&self, name: &str, bytes: &[u8]) -> io::Result<()> {
        fs::create_dir_all(&self.place)?;
        let file = self.file(name);
        let number = self.writes.fetch_add(1, Ordering::Relaxed);
        let half = file.with_extension(format!("{number}.{HALF}"));
        fs::write(&half, bytes)?;
        fs::rename(&half, file).inspect_err(|_| drop(fs::remove_file(&half)))
    }

    /// Deletes what a dead write left, then the oldest files over `limit` bytes.
    pub fn prune(&self, limit: u64) {
        let Ok(files) = fs::read_dir(&self.place) else {
            return; // nothing was kept yet
        };
        let mut files: Vec<_> = files.flatten().filter_map(|file| look(&file)).collect();
        files.sort_by_key(|file| std::cmp::Reverse(file.written));
        let mut total = 0;
        for file in files {
            let half = file.path.extension().is_some_and(|end| end == HALF);
            let dead = half && file.written.elapsed().is_ok_and(|age| age > DEAD);
            total += file.size;
            if (dead || total > limit)
                && let Err(error) = fs::remove_file(&file.path)
            {
                tracing::warn!(%error, "an old picture couldn't be deleted");
            }
        }
    }
}

/// `None` for a file that has gone meanwhile: a finished write renames its own.
fn look(file: &DirEntry) -> Option<Kept> {
    let facts = file.metadata().ok()?;
    Some(Kept {
        path: file.path(),
        size: facts.len(),
        written: facts.modified().ok()?,
    })
}

#[cfg(test)]
mod tests {
    use std::fs::File;
    use std::time::{Duration, SystemTime};

    use super::Folder;

    #[test]
    fn the_oldest_go_first_when_there_are_too_many() {
        let place = tempfile::tempdir().expect("a folder");
        let folder = Folder::new(place.path().to_owned());
        for (age, name) in ["new", "older", "oldest"].iter().enumerate() {
            folder.save(name, &[0; 100]).expect("saved");
            let written = SystemTime::now() - Duration::from_secs(60 * (age as u64 + 1));
            let file = File::options().write(true).open(folder.file(name));
            file.and_then(|file| file.set_modified(written))
                .expect("aged");
        }
        folder.prune(250);
        assert!(folder.load("new").is_some());
        assert!(folder.load("older").is_some());
        assert!(folder.load("oldest").is_none());
    }

    #[test]
    fn what_a_dead_write_left_goes_and_a_live_one_stays() {
        let place = tempfile::tempdir().expect("a folder");
        let folder = Folder::new(place.path().to_owned());
        let (dead, live) = (place.path().join("a.0.half"), place.path().join("b.1.half"));
        std::fs::write(&dead, "x").expect("written");
        std::fs::write(&live, "x").expect("written");
        let long_ago = SystemTime::now() - Duration::from_hours(1);
        let file = File::options().write(true).open(&dead);
        file.and_then(|file| file.set_modified(long_ago))
            .expect("aged");
        folder.prune(1000);
        assert!(!dead.exists());
        assert!(live.exists());
    }
}
