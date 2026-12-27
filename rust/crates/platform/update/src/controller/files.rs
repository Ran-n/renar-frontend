/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:26.934217
+ Revised: 	2026/12/27 23:00:18.023660
*/

//! The updater's files: the verified download, its unfinished `.part`, and the clearing of older ones.

use std::path::{Path, PathBuf};

use super::Updater;
use crate::install::{LOG, PENDING_NOTE, SIGNATURE};
use crate::release::Offer;
use crate::signature::PublicKey;
use crate::verify::{Verdict, file_verdict};

/// What an unfinished download's name ends with.
pub(crate) const PART: &str = ".part";

/// The verdict on `path`, worked out off the screen's thread: it reads the whole file.
pub(crate) async fn verdict_of(
    offer: &Offer,
    path: &Path,
    keys: &[PublicKey],
) -> std::io::Result<(Verdict, Option<String>)> {
    let (offer, path, keys) = (offer.clone(), path.to_owned(), keys.to_vec());
    let reading = tokio::task::spawn_blocking(move || file_verdict(&offer, &path, &keys));
    reading.await.map_err(std::io::Error::other)?
}

impl Updater {
    /// Where the verified file of `offer` is kept.
    pub(crate) fn file_of(&self, offer: &Offer) -> PathBuf {
        self.0.folder.join(&offer.file)
    }

    /// Where the bytes of `offer` are kept until they are verified.
    pub(crate) fn part_of(&self, offer: &Offer) -> PathBuf {
        self.0.folder.join(format!("{}{PART}", offer.file))
    }

    /// The download of `offer` an earlier run left, when it is still the signed release.
    pub(crate) async fn verified_file(&self, offer: &Offer) -> Option<PathBuf> {
        let path = self.file_of(offer);
        if !path.is_file() {
            return None;
        }
        match verdict_of(offer, &path, &self.0.keys).await {
            Ok((Verdict::Intact, _)) => Some(path),
            Ok((_, problem)) => {
                let problem = problem.unwrap_or_default();
                tracing::warn!(%problem, "an earlier update download is not the signed release");
                None
            }
            Err(error) => {
                tracing::warn!(%error, "an earlier update download couldn't be read");
                None
            }
        }
    }

    /// Deletes every file in the downloads folder but the offered release's own (the file, its unfinished `.part`, and
    /// what installing it puts beside it) and the note of a started setup, so old downloads don't pile up. Nothing
    /// happens until a check was answered: offline, no release is known, and the verified file waiting to be installed
    /// would go too. Nor while a file is handed to the installer, which reads it.
    pub fn cleanup(&self) {
        // the list and the deletions happen under the lock, which a starting download takes too: its `.part` can
        // never be listed here and deleted
        let held = self.held();
        if !held.checked_ok || self.is_handing() {
            return;
        }
        let offered = held.snapshot.offer.iter().flat_map(names_in_use);
        let keep: Vec<String> = offered.chain([PENDING_NOTE.to_owned()]).collect();
        let Ok(entries) = std::fs::read_dir(&self.0.folder) else {
            return;
        };
        for entry in entries.flatten() {
            let name = entry.file_name();
            if keep.iter().any(|kept| name.to_str() == Some(kept)) {
                continue;
            }
            if let Err(error) = std::fs::remove_file(entry.path()) {
                tracing::warn!(%error, "an old update file couldn't be deleted");
            }
        }
    }
}

fn names_in_use(offer: &Offer) -> [String; 4] {
    ["", PART, SIGNATURE, LOG].map(|ending| format!("{}{ending}", offer.file))
}
