/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:32:07.970020
+ Revised: 	2026/12/29 20:30:01.236630
*/

//! The system's own store for secrets (Android's keystore, Windows Credential Manager), so the session never sits in a
//! file that the app or a backup can read as plain text. What the secrets mean belongs to the callers.

#[cfg(target_os = "android")]
mod android;
#[cfg_attr(target_family = "wasm", path = "queue_web.rs")]
mod queue;
pub mod rehearsal;
#[cfg(not(any(windows, target_os = "android", target_family = "wasm")))]
mod unsupported;
#[cfg(target_family = "wasm")]
mod web;
#[cfg(windows)]
mod windows;

#[cfg(not(target_family = "wasm"))]
use std::time::Duration;

#[cfg(target_os = "android")]
use android as store;
#[cfg(not(any(windows, target_os = "android", target_family = "wasm")))]
use unsupported as store;
#[cfg(target_family = "wasm")]
use web as store;
#[cfg(windows)]
use windows as store;

pub use queue::{later, settle};

/// Between two tries to delete a secret.
#[cfg(not(target_family = "wasm"))]
const PAUSE: Duration = Duration::from_millis(100);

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
    /// The stored value, or `None` when nothing is stored. An empty one is nothing: [`Self::erase`] may leave it.
    ///
    /// # Errors
    /// [`VaultError`] when the store refuses or the value can't be read.
    pub fn load(self) -> Result<Option<String>, VaultError> {
        Ok(store::load(self.0)?.filter(|value| !value.is_empty()))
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

    /// Removes the value for good, also from a store that refuses to: it is asked again after a moment, and then has
    /// the value replaced by an empty one, which [`Self::load`] takes for none. It may wait, so do it in
    /// [`later`].
    ///
    /// # Errors
    /// [`VaultError`] when the store refuses all of it: the value is still there.
    pub fn erase(self) -> Result<(), VaultError> {
        erase(|| self.forget(), || self.save(""))
    }
}

fn erase(
    forget: impl Fn() -> Result<(), VaultError>,
    empty: impl FnOnce() -> Result<(), VaultError>,
) -> Result<(), VaultError> {
    forget()
        .or_else(|_| {
            // a browser cannot wait, and has nothing to wait for
            #[cfg(not(target_family = "wasm"))]
            std::thread::sleep(PAUSE);
            forget()
        })
        .or_else(|_| empty())
}

#[cfg(test)]
mod tests {
    use std::cell::Cell;

    use super::{VaultError, erase, is_local};

    /// Whether a store that refuses to delete `refusals` times was asked to empty the secret, and whether that ended
    /// well when it `saves` or not.
    fn erased(refusals: u32, saves: Result<(), VaultError>) -> (bool, bool) {
        let (asked, emptied) = (Cell::new(0), Cell::new(false));
        let forget = || {
            asked.set(asked.get() + 1);
            if asked.get() > refusals {
                Ok(())
            } else {
                Err(VaultError::Unsupported)
            }
        };
        let empty = || {
            emptied.set(true);
            saves
        };
        let ended = erase(forget, empty).is_ok();
        (emptied.get(), ended)
    }

    #[test]
    fn a_secret_that_is_not_deleted_at_once_is_deleted_later_or_emptied() {
        assert_eq!(erased(0, Ok(())), (false, true));
        assert_eq!(erased(1, Ok(())), (false, true));
        assert_eq!(erased(2, Ok(())), (true, true));
        assert_eq!(erased(2, Err(VaultError::Unsupported)), (true, false));
    }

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
