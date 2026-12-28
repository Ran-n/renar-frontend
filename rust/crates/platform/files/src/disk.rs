/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 15:01:51.576391
+ Revised: 	2026/12/28 16:33:09.670550
*/

//! The disk, and what else is waited for on a thread of its own, so that the window stays alive meanwhile.

use std::error::Error;
use std::fs;
use std::path::Path;

use futures_channel::oneshot;

use crate::{File, FileError};

pub fn refused(error: impl Into<Box<dyn Error>>) -> FileError {
    FileError::System(error.into().to_string())
}

/// Runs `work` on a thread of its own.
pub async fn aside<T: Send + 'static>(
    work: impl FnOnce() -> Result<T, FileError> + Send + 'static,
) -> Result<T, FileError> {
    let (done, answer) = oneshot::channel();
    std::thread::spawn(move || drop(done.send(work())));
    answer
        .await
        .unwrap_or_else(|_| Err(refused("the work broke")))
}

/// What the file at `path` holds, which goes by `name`. One over `limit` bytes is refused before it is read.
pub fn read(path: &Path, name: String, limit: usize) -> Result<File, FileError> {
    let size = fs::metadata(path).map_err(refused)?.len();
    if usize::try_from(size).map_or(true, |size| size > limit) {
        return Err(FileError::TooLarge(limit));
    }
    let bytes = fs::read(path).map_err(refused)?;
    Ok(File { name, bytes })
}

#[cfg(all(test, windows))]
mod tests {
    use super::read;
    use crate::FileError;

    #[test]
    fn a_file_over_the_limit_is_refused_and_one_at_it_is_read() {
        let folder = tempfile::tempdir().expect("a folder");
        let path = folder.path().join("7");
        std::fs::write(&path, b"1234").expect("written");
        let read = |limit| read(&path, "Mar.json".to_owned(), limit);
        assert_eq!(read(3), Err(FileError::TooLarge(3)));
        let file = read(4).expect("read");
        assert_eq!(
            (file.name.as_str(), &*file.bytes),
            ("Mar.json", &b"1234"[..])
        );
    }
}
