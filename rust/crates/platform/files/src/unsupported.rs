/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:55:24.858401
+ Revised: 	2026/12/25 14:19:34.620012
*/

//! Platforms without it yet: every call says so.

use std::path::Path;

use crate::{File, FileError, Saved};

#[expect(
    clippy::unused_async,
    reason = "the same call as Android's, which waits"
)]
pub async fn pick(_kinds: &[&str], _limit: usize) -> Result<Option<File>, FileError> {
    Err(FileError::Unsupported)
}

#[expect(
    clippy::unused_async,
    reason = "the same call as Android's, which waits"
)]
pub async fn save(_file: &Path, _name: &str, _kind: &str) -> Result<Saved, FileError> {
    Err(FileError::Unsupported)
}

#[expect(
    clippy::unused_async,
    reason = "the same call as Windows's, which waits"
)]
pub async fn copied_text() -> Result<Option<String>, FileError> {
    Err(FileError::Unsupported)
}

pub fn share(_file: &File, _kind: &str) -> Result<(), FileError> {
    Err(FileError::Unsupported)
}
