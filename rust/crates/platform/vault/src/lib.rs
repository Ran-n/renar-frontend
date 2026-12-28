/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:32:07.970020
+ Revised: 	2026/12/28 04:18:26.421048
*/

//! The system's own store for secrets (Android's keystore, Windows Credential Manager), so the session never sits in a
//! file that the app or a backup can read as plain text. What the secrets mean belongs to the callers.

#[cfg(target_os = "android")]
mod android;
pub mod rehearsal;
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

/// Whether this copy was built for a server on this computer, or a test gave it one. It keeps its session and its
/// files apart from the installed app's, which would otherwise be signed out by a trial.
#[must_use]
pub fn is_trial() -> bool {
    rehearsal::server().is_some() || is_local(option_env!("RENAR_API_URL"))
}

/// Whether the address a build was given is this computer's; without one a build talks to the bench server on it.
fn is_local(address: Option<&str>) -> bool {
    let host = |address: &str| {
        let rest = address.split_once("://").map_or(address, |(_, rest)| rest);
        if rest.starts_with("[::1]") {
            return "[::1]".to_owned();
        }
        let end = rest.find([':', '/']).unwrap_or(rest.len());
        rest[..end].to_owned()
    };
    address
        .is_none_or(|address| ["localhost", "127.0.0.1", "[::1]"].contains(&host(address).as_str()))
}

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

#[cfg(test)]
mod tests {
    use super::is_local;

    #[test]
    fn only_a_copy_for_this_computer_s_server_is_a_trial() {
        let trials = [
            None,
            Some("http://127.0.0.1:8677"),
            Some("https://localhost:8443"),
            Some("http://[::1]:8000"),
        ];
        assert!(trials.into_iter().all(is_local));
        assert!(!is_local(Some("https://api.renar.app")));
        assert!(!is_local(Some("https://localhost.example.org/x")));
    }
}
