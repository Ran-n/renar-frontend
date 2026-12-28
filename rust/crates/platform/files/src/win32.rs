/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:57:07.893304
+ Revised: 	2026/12/28 16:33:08.580705
*/

//! Windows: its own open and "save as" dialogs, its share sheet (`share.rs`) and its clipboard (`clipboard.rs`). The
//! dialogs and the disk are waited for on a thread of their own, so the window stays alive meanwhile.

mod clipboard;
mod rehearsed;
mod share;
mod write;

use std::path::Path;

use renar_platform_vault::rehearsal;
use rfd::FileDialog;

use crate::disk::{self, aside, refused};
use crate::{File, FileError, Saved, Shared};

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

/// The file at `path`, of at most `limit` bytes.
fn read(path: &Path, limit: usize) -> Result<File, FileError> {
    let name = path.file_name().unwrap_or_default();
    disk::read(path, name.to_string_lossy().into_owned(), limit)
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
    use super::extensions;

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
}
