/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:13.119749
+ Revised: 	2026/12/24 09:41:13.119749
*/

//! The saved session's token, in the app's private folder.
//!
//! The test version keeps it in a plain private file; the Flet app keeps it in Android's keystore, which a full port
//! must do too.

use std::{fs, io, path::PathBuf};

fn file() -> PathBuf {
    #[cfg(target_os = "android")]
    let folder = PathBuf::from("/data/data/app.renar.rust/files");
    #[cfg(not(target_os = "android"))]
    let folder = std::env::temp_dir().join("renar-rust");
    folder.join("session")
}

/// The saved token, if there is one.
pub fn load() -> Option<String> {
    fs::read_to_string(file())
        .ok()
        .filter(|token| !token.is_empty())
}

/// Saves `token` for the next start.
pub fn save(token: &str) -> io::Result<()> {
    let file = file();
    if let Some(folder) = file.parent() {
        fs::create_dir_all(folder)?;
    }
    fs::write(file, token)
}

/// Forgets the saved token.
pub fn forget() {
    if let Err(error) = fs::remove_file(file())
        && error.kind() != io::ErrorKind::NotFound
    {
        tracing::warn!(%error, "could not delete the saved session");
    }
}
