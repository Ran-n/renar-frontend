/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:55:24.782283
+ Revised: 	2026/12/29 20:30:00.566438
*/

//! Files between Renar and other apps: the system's picker, its "save as", its share sheet, and the text on its
//! clipboard. What a file must hold belongs to the callers.

use std::path::Path;

#[cfg(target_os = "android")]
mod android;
#[cfg(any(target_os = "android", windows))]
mod disk;
#[cfg(not(any(target_os = "android", windows, target_family = "wasm")))]
mod unsupported;
#[cfg(target_family = "wasm")]
mod web;
#[cfg(windows)]
mod win32;

#[cfg(target_os = "android")]
use android as system;
#[cfg(not(any(target_os = "android", windows, target_family = "wasm")))]
use unsupported as system;
#[cfg(target_family = "wasm")]
use web as system;
#[cfg(target_family = "wasm")]
pub use web::download;
#[cfg(windows)]
use win32 as system;

/// Why no file came or went.
#[derive(Debug, thiserror::Error, PartialEq, Eq)]
pub enum FileError {
    /// This platform can't do it yet.
    #[error("not possible on this platform")]
    Unsupported,
    /// The picked file is over the limit asked for.
    #[error("the file is over {0} bytes")]
    TooLarge(usize),
    /// The system refused.
    #[error("the system refused: {0}")]
    System(String),
}

/// A file: its name and what it holds.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct File {
    /// The name, with its extension.
    pub name: String,
    /// The contents.
    pub bytes: Vec<u8>,
}

/// What goes to another app: a file, words, or both.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Shared {
    /// The file. An app that takes both may show the words under it, and one that takes only pictures drops them.
    pub file: Option<File>,
    /// The words, an address among them.
    pub text: Option<String>,
}

/// How asking where to save a file ended.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Saved {
    /// It is where the person chose.
    Done,
    /// The person closed the dialog: nothing was saved, and nothing went wrong.
    Cancelled,
}

/// Lets the person pick one file of the MIME types `kinds`, of at most `limit` bytes. `None` when they close it.
///
/// # Errors
/// [`FileError`] when the picker can't open, or the file can't be read or is too large.
pub async fn pick(kinds: &[&str], limit: usize) -> Result<Option<File>, FileError> {
    match system::pick(kinds, limit).await? {
        Some(file) if file.bytes.len() > limit => Err(FileError::TooLarge(limit)),
        picked => Ok(picked),
    }
}

/// Whether [`copied_text`] can answer on this platform.
pub const READS_CLIPBOARD: bool = cfg!(any(windows, target_os = "android", target_family = "wasm"));

/// The text on the system's clipboard, or `None` when it holds none.
///
/// # Errors
/// [`FileError`] when the system refuses, or where [`READS_CLIPBOARD`] is `false`.
pub async fn copied_text() -> Result<Option<String>, FileError> {
    system::copied_text().await
}

/// Lets the person choose where a copy of the file at `file` goes, with `name` suggested; it is of the MIME type `kind`.
/// The caller's own `file` stays where it is.
///
/// # Errors
/// [`FileError`] when the dialog can't open, or the copy can't be written.
pub async fn save(file: &Path, name: &str, kind: &str) -> Result<Saved, FileError> {
    system::save(file, name, kind).await
}

/// Opens the share sheet on `shared`, whose file is of the MIME type `kind`. Windows opens it only from the thread its window belongs
/// to, the one the screens are drawn on.
///
/// # Errors
/// [`FileError`] when it can't be written or handed on.
pub fn share(shared: &Shared, kind: &str) -> Result<(), FileError> {
    system::share(shared, kind)
}
