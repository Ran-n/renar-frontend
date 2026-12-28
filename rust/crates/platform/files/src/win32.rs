/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:57:07.893304
+ Revised: 	2026/12/28 04:18:25.947435
*/

//! Windows: its own open and "save as" dialogs, its share sheet (`share.rs`) and its clipboard (`clipboard.rs`). The
//! dialogs and the disk are waited for on a thread of their own, so the window stays alive meanwhile.

mod clipboard;
mod rehearsed;
mod share;
mod write;

use std::error::Error;
use std::fs;
use std::path::Path;

use futures_channel::oneshot;
use renar_platform_vault::rehearsal;
use rfd::FileDialog;

use crate::{File, FileError, Saved, Shared};

fn refused(error: impl Into<Box<dyn Error>>) -> FileError {
    FileError::System(error.into().to_string())
}

/// Runs `work` on a thread of its own.
async fn aside<T: Send + 'static>(
    work: impl FnOnce() -> Result<T, FileError> + Send + 'static,
) -> Result<T, FileError> {
    let (done, answer) = oneshot::channel();
    std::thread::spawn(move || drop(done.send(work())));
    answer
        .await
        .unwrap_or_else(|_| Err(refused("the work broke")))
}

/// The extensions of the MIME types `kinds`. A type that says nothing about the file ("plain bytes") has none: it is
/// there for the phones that know no better.
fn extensions(kinds: &[&str]) -> Vec<&'static str> {
    let mut all = Vec::new();
    for kind in kinds {
        let known: &[&str] = match *kind {
            "image/png" => &["png"],
            "image/jpeg" => &["jpg", "jpeg"],
            "image/webp" => &["webp"],
            "application/json" => &["json"],
            "application/x-7z-compressed" => &["7z"],
            "application/zip" | "application/x-zip-compressed" => &["zip"],
            _ => &[],
        };
        all.extend(known);
    }
    all.dedup();
    all
}

/// A dialog that lists only files with one of `extensions`; with none, every file.
fn dialog(extensions: &[&str]) -> FileDialog {
    if extensions.is_empty() {
        return FileDialog::new();
    }
    let shown: Vec<_> = extensions.iter().map(|one| format!("*.{one}")).collect();
    FileDialog::new().add_filter(shown.join(", "), extensions)
}

pub async fn pick(kinds: &[&str], limit: usize) -> Result<Option<File>, FileError> {
    let extensions = extensions(kinds);
    aside(move || {
        let picked = match rehearsal::folder() {
            Some(run) => rehearsed::picked(run, &extensions),
            None => dialog(&extensions).pick_file(),
        };
        picked.map(|path| read(&path, limit)).transpose()
    })
    .await
}

/// The file at `path`. One over `limit` bytes is refused before it is read.
fn read(path: &Path, limit: usize) -> Result<File, FileError> {
    let size = fs::metadata(path).map_err(refused)?.len();
    if usize::try_from(size).map_or(true, |size| size > limit) {
        return Err(FileError::TooLarge(limit));
    }
    let name = path.file_name().unwrap_or_default();
    Ok(File {
        name: name.to_string_lossy().into_owned(),
        bytes: fs::read(path).map_err(refused)?,
    })
}

pub async fn save(file: &Path, name: &str, _kind: &str) -> Result<Saved, FileError> {
    let (file, name) = (file.to_owned(), name.to_owned());
    aside(move || {
        let extension = Path::new(&name).extension().and_then(|text| text.to_str());
        let chosen = match rehearsal::folder() {
            Some(run) => Some(rehearsed::target(run, &name).map_err(refused)?),
            None => dialog(extension.as_slice())
                .set_file_name(&name)
                .save_file(),
        };
        let Some(target) = chosen else {
            return Ok(Saved::Cancelled);
        };
        write::copy(&file, &target).map_err(refused)?;
        Ok(Saved::Done)
    })
    .await
}

pub fn share(shared: &Shared, kind: &str) -> Result<(), FileError> {
    match rehearsal::folder() {
        Some(run) => rehearsed::share(run, shared).map_err(refused),
        None => share::share(shared, kind),
    }
}

pub async fn copied_text() -> Result<Option<String>, FileError> {
    match rehearsal::folder() {
        Some(run) => Ok(rehearsed::copied(run)),
        None => clipboard::copied_text().await,
    }
}

#[cfg(test)]
mod tests {
    use super::{extensions, read};
    use crate::FileError;

    #[test]
    fn the_dialog_lists_what_the_flet_app_s_did() {
        let pictures = ["image/png", "image/jpeg", "image/webp"];
        assert_eq!(extensions(&pictures), ["png", "jpg", "jpeg", "webp"]);
        let theme = ["application/json", "text/plain", "application/octet-stream"];
        assert_eq!(extensions(&theme), ["json"]);
        let import = [
            "application/x-7z-compressed",
            "application/zip",
            "application/x-zip-compressed",
            "application/octet-stream",
        ];
        assert_eq!(extensions(&import), ["7z", "zip"]);
    }

    #[test]
    fn a_file_over_the_limit_is_refused_and_one_at_it_is_read() {
        let folder = tempfile::tempdir().expect("a folder");
        let path = folder.path().join("Mar.json");
        std::fs::write(&path, b"1234").expect("written");
        assert_eq!(read(&path, 3), Err(FileError::TooLarge(3)));
        let file = read(&path, 4).expect("read");
        assert_eq!(
            (file.name.as_str(), &*file.bytes),
            ("Mar.json", &b"1234"[..])
        );
    }
}
