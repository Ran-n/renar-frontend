/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:27.570989
+ Revised: 	2026/12/28 09:31:14.045577
*/

//! Handing a verified file to the system: Android's installer on a phone, the setup on Windows.

#[cfg(target_os = "android")]
pub mod android;
#[cfg(windows)]
pub mod windows;

use std::path::{Path, PathBuf};

use crate::release::Offer;

/// The note of a setup that was started (Windows), in the downloads folder.
pub(crate) const PENDING_NOTE: &str = "renar-setup-pending.txt";
/// What the name of a setup's log adds to the setup's.
pub(crate) const LOG: &str = ".log";
/// What the name of a release's signature file adds to the release's.
pub(crate) const SIGNATURE: &str = ".minisig";

/// What came of handing an update over.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Handed {
    /// Android's install question is open (or opens when the app is next in front).
    Started,
    /// Android first wants the reader to allow installs from Renar: its settings screen is open.
    NeedsPermission,
    /// The setup runs and waits for the app to close, which it must do now (Windows).
    Closing,
    /// The user didn't give the administrator rights the update needs: nothing changed (Windows).
    Declined,
    /// An earlier press is still handing it over.
    Busy,
    /// The verified file was deleted since: the update is on offer again, to be downloaded once more.
    Gone,
    /// It couldn't be handed over, in words for the log.
    Error(String),
}

/// Reads the installer's answer: `started`, `needs_permission`, or `error:<why>`.
#[must_use]
pub fn handed_of(answer: &str) -> Handed {
    match answer {
        "started" => Handed::Started,
        "needs_permission" => Handed::NeedsPermission,
        other => {
            let why = other.strip_prefix("error:").unwrap_or(other);
            let why = if why.is_empty() {
                "no answer from the installer"
            } else {
                why
            };
            tracing::error!(why, "the installer couldn't be started");
            Handed::Error(why.to_owned())
        }
    }
}

/// The folder downloads are kept in, in the app's cache; `None` when the system names none.
#[must_use]
pub fn downloads_folder() -> Option<PathBuf> {
    cache_folder().map(|cache| cache.join("updates"))
}

#[cfg(target_os = "android")]
fn cache_folder() -> Option<PathBuf> {
    android::cache_folder()
        .inspect_err(|error| tracing::warn!(%error, "Android names no cache folder"))
        .ok()
}

#[cfg(not(target_os = "android"))]
fn cache_folder() -> Option<PathBuf> {
    let local = std::env::var_os("LOCALAPPDATA").or_else(|| std::env::var_os("XDG_CACHE_HOME"))?;
    Some(PathBuf::from(local).join("Breren").join("Renar"))
}

/// Whether an update can be put in place of this copy: a portable copy on Windows has no installer that would.
#[must_use]
pub fn can_install() -> bool {
    #[cfg(windows)]
    {
        windows::this_copy().is_some()
    }
    #[cfg(not(windows))]
    {
        true
    }
}

/// The version whose setup stopped before it finished, from the note it left in `downloads`; told once. It may wait
/// a few seconds for a setup in its last moments, so it works off the screen's thread.
pub async fn stopped_setup(downloads: PathBuf) -> Option<String> {
    let reading = tokio::task::spawn_blocking(move || stopped_setup_now(&downloads));
    reading.await.unwrap_or_else(|error| {
        tracing::error!(%error, "a setup's note couldn't be read");
        None
    })
}

#[cfg(windows)]
fn stopped_setup_now(downloads: &Path) -> Option<String> {
    windows::stopped_setup(downloads)
}

#[cfg(not(windows))]
fn stopped_setup_now(_downloads: &Path) -> Option<String> {
    None
}

/// Hands the verified file of `offer` at `file` to the system's installer. It copies or reads the whole file, and
/// waits for the user where Windows asks them, so it works off the screen's thread.
pub async fn hand_over(file: PathBuf, offer: Offer) -> Handed {
    let handing = tokio::task::spawn_blocking(move || hand_over_now(&file, &offer));
    handing
        .await
        .unwrap_or_else(|error| Handed::Error(error.to_string()))
}

#[cfg(target_os = "android")]
fn hand_over_now(file: &Path, _offer: &Offer) -> Handed {
    android::install(file)
}

#[cfg(windows)]
fn hand_over_now(file: &Path, offer: &Offer) -> Handed {
    windows::run_setup(file, offer)
}

#[cfg(not(any(target_os = "android", windows)))]
fn hand_over_now(_file: &Path, _offer: &Offer) -> Handed {
    Handed::Error("this system has no installer to hand an update to".into())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_installers_answer_is_read_as_the_released_app_read_it() {
        assert_eq!(handed_of("started"), Handed::Started);
        assert_eq!(handed_of("needs_permission"), Handed::NeedsPermission);
        assert_eq!(
            handed_of("error:no install session"),
            Handed::Error("no install session".into())
        );
        assert_eq!(
            handed_of("error:"),
            Handed::Error("no answer from the installer".into())
        );
        assert_eq!(
            handed_of(""),
            Handed::Error("no answer from the installer".into())
        );
    }
}
