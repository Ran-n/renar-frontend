/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:55:24.782283
+ Revised: 	2026/12/24 23:00:20.853937
*/

//! Files between Renar and other apps: the system's picker, and its share sheet. What a file must hold belongs to the
//! callers.

#[cfg(target_os = "android")]
mod android;
#[cfg(not(target_os = "android"))]
mod unsupported;

#[cfg(target_os = "android")]
use android as system;
#[cfg(not(target_os = "android"))]
use unsupported as system;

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

/// Opens the share sheet on `file`, of the MIME type `kind`.
///
/// # Errors
/// [`FileError`] when it can't be written or handed on.
pub fn share(file: &File, kind: &str) -> Result<(), FileError> {
    system::share(file, kind)
}
