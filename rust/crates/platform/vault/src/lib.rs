/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:32:07.970020
+ Revised: 	2026/12/24 23:00:21.578310
*/

//! The system's own store for secrets (Android's keystore, Windows Credential Manager), so the session never sits in a
//! file that the app or a backup can read as plain text. What the secrets mean belongs to the callers.

#[cfg(target_os = "android")]
mod android;
#[cfg(not(any(windows, target_os = "android")))]
mod unsupported;
#[cfg(windows)]
mod windows;

#[cfg(target_os = "android")]
use android as store;
#[cfg(not(any(windows, target_os = "android")))]
use unsupported as store;
#[cfg(windows)]
use windows as store;

/// Why the store couldn't keep or give a secret.
#[derive(Debug, thiserror::Error, PartialEq, Eq)]
pub enum VaultError {
    /// This platform has no store.
    #[error("secrets aren't kept on this platform")]
    Unsupported,
    /// The store refused, or what it holds can't be read. The text never holds the secret.
    #[error("the secret store refused: {0}")]
    Store(String),
}

/// One secret, by name: letters, digits, `_`, `-` and `.`, at most 64.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Secret<'a>(pub &'a str);

impl Secret<'_> {
    /// The stored value, or `None` when nothing is stored.
    ///
    /// # Errors
    /// [`VaultError`] when the store refuses or the value can't be read.
    pub fn load(self) -> Result<Option<String>, VaultError> {
        store::load(self.0)
    }

    /// Stores `value`, replacing any stored one.
    ///
    /// # Errors
    /// [`VaultError`] when the store refuses.
    pub fn save(self, value: &str) -> Result<(), VaultError> {
        store::save(self.0, value)
    }

    /// Removes the value; nothing stored is not an error.
    ///
    /// # Errors
    /// [`VaultError`] when the store refuses.
    pub fn forget(self) -> Result<(), VaultError> {
        store::forget(self.0)
    }
}
