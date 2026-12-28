/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:27.018923
+ Revised: 	2026/12/28 09:31:13.908997
*/

//! The updater's state through a check, a download and what is kept on disk.

use std::path::Path;
use std::time::Duration;

use futures_util::StreamExt;
use futures_util::stream;
use reqwest::Client;
use tempfile::TempDir;

use super::*;
use crate::Handed;
use crate::download::{Body, Limits, OpenError, Outcome, Sent, Source};
use crate::verify::tests::{FILE, offer_of};

/// A server that sends `bytes`, whatever was asked for.
struct Sends(&'static [u8]);

impl Source for Sends {
    async fn open(&self, _from: u64) -> Result<Body, OpenError> {
        let pieces: Vec<_> = self.0.chunks(5).map(|piece| Ok(piece.to_vec())).collect();
        Ok(Body {
            sent: Sent::Whole,
            length: None,
            chunks: stream::iter(pieces).boxed(),
        })
    }
}

const QUICK: Limits = Limits {
    attempts: 1,
    pause: Duration::from_millis(1),
    deadline: Duration::from_secs(30),
    idle: Duration::from_secs(5),
};

fn updater(folder: &Path, keys: Vec<PublicKey>) -> Updater {
    let feed = Feed::Forges {
        client: Client::new(),
    };
    Updater::new(feed, "0.30.0", folder.join("updates"), keys)
}

fn found(offer: &Offer) -> Checked {
    Checked {
        offer: Some(offer.clone()),
        notice: None,
        newest: Some(offer.version.clone()),
    }
}

fn scratch() -> TempDir {
    tempfile::tempdir().expect("a scratch folder")
}

#[tokio::test]
async fn a_found_release_is_available_and_nothing_newer_is_idle() {
    let folder = scratch();
    let (offer, key) = offer_of(FILE);
    let updater = updater(folder.path(), vec![key]);
    assert_eq!(updater.snapshot().state, State::Idle);
    assert_eq!(updater.record(found(&offer)).await, Some(offer));
    assert_eq!(updater.snapshot().state, State::Available);
    assert_eq!(updater.record(Checked::default()).await, None);
    assert_eq!(updater.snapshot().state, State::Idle);
}

#[tokio::test]
async fn a_download_that_verifies_is_ready_under_its_own_name() {
    let folder = scratch();
    let (offer, key) = offer_of(FILE);
    let updater = updater(folder.path(), vec![key]);
    updater.record(found(&offer)).await;
    let news = updater.watch();
    assert_eq!(
        updater.download_from(&Sends(FILE), QUICK).await,
        Some(Outcome::Ok)
    );
    let snapshot = updater.snapshot();
    assert_eq!((snapshot.state, snapshot.percent), (State::Ready, 100));
    let file = snapshot.file.expect("a verified file");
    assert_eq!(
        file.file_name().and_then(|name| name.to_str()),
        Some("renar-0.31.0-arm64-v8a.apk")
    );
    assert_eq!(std::fs::read(&file).expect("kept"), FILE);
    assert!(!updater.part_of(&offer).exists());
    assert!(news.has_changed().expect("the updater lives"));
    // a second press does nothing
    assert_eq!(updater.download_from(&Sends(FILE), QUICK).await, None);
}

#[tokio::test]
async fn other_bytes_than_the_release_are_damaged_deleted_and_on_offer_again() {
    let folder = scratch();
    let (offer, key) = offer_of(FILE);
    let updater = updater(folder.path(), vec![key]);
    updater.record(found(&offer)).await;
    let wrong: &'static [u8] = b"the bytes of the new versioN";
    assert_eq!(
        updater.download_from(&Sends(wrong), QUICK).await,
        Some(Outcome::Damaged)
    );
    let snapshot = updater.snapshot();
    assert_eq!(
        (snapshot.state, snapshot.percent, snapshot.file),
        (State::Available, 0, None)
    );
    assert!(!updater.part_of(&offer).exists());
    assert!(!updater.file_of(&offer).exists());
}

#[tokio::test]
async fn a_release_no_trusted_key_signed_is_never_kept() {
    let folder = scratch();
    let (offer, _) = offer_of(FILE);
    let updater = updater(folder.path(), Vec::new());
    updater.record(found(&offer)).await;
    assert_eq!(
        updater.download_from(&Sends(FILE), QUICK).await,
        Some(Outcome::Unsigned)
    );
    assert!(!updater.file_of(&offer).exists());
}

#[tokio::test]
async fn a_verified_download_from_an_earlier_run_is_ready_at_the_next_check() {
    let folder = scratch();
    let (offer, key) = offer_of(FILE);
    let updater = updater(folder.path(), vec![key]);
    std::fs::create_dir_all(folder.path().join("updates")).expect("made");
    std::fs::write(updater.file_of(&offer), FILE).expect("written");
    updater.record(found(&offer)).await;
    assert_eq!(updater.snapshot().state, State::Ready);
    // a file that was changed since is not
    std::fs::write(updater.file_of(&offer), b"changed").expect("written");
    updater.record(found(&offer)).await;
    assert_eq!(updater.snapshot().state, State::Available);
}

#[tokio::test]
async fn a_failed_check_keeps_the_known_release_and_says_it_failed() {
    let folder = scratch();
    let (offer, key) = offer_of(FILE);
    let updater = updater(folder.path(), vec![key]);
    updater.record(found(&offer)).await;
    assert_eq!(updater.record_failure(), Some(offer));
    let snapshot = updater.snapshot();
    assert_eq!(
        (snapshot.state, snapshot.notice),
        (State::Available, Some(Notice::CheckFailed))
    );
}

#[tokio::test]
async fn old_downloads_go_only_after_a_check_was_answered() {
    let folder = scratch();
    let (offer, key) = offer_of(FILE);
    let updater = updater(folder.path(), vec![key]);
    let downloads = folder.path().join("updates");
    std::fs::create_dir_all(&downloads).expect("made");
    let old = downloads.join("renar-0.29.0-arm64-v8a.apk");
    let part = updater.part_of(&offer);
    let note = downloads.join(crate::install::PENDING_NOTE);
    for file in [&old, &part, &note] {
        std::fs::write(file, b"x").expect("written");
    }
    updater.cleanup();
    assert!(old.exists(), "offline, nothing is known: nothing goes");
    updater.record(found(&offer)).await;
    updater.cleanup();
    assert!(!old.exists());
    assert!(
        part.exists(),
        "the offered release's unfinished download is kept"
    );
    assert!(note.exists(), "the next start reads it");
}

#[tokio::test]
async fn nothing_is_changed_or_deleted_under_a_file_being_handed_over() {
    let folder = scratch();
    let (offer, key) = offer_of(FILE);
    let updater = updater(folder.path(), vec![key]);
    updater.record(found(&offer)).await;
    updater.download_from(&Sends(FILE), QUICK).await;
    assert!(updater.begin_handing());
    assert!(!updater.begin_handing(), "one at a time");
    // meanwhile the release was taken back
    assert_eq!(
        updater.record(Checked::default()).await,
        Some(offer.clone())
    );
    updater.cleanup();
    assert!(updater.file_of(&offer).exists());
    assert_eq!(updater.snapshot().state, State::Ready);
}

/// Each press failed with "Couldn't start the installer." until the next check.
#[tokio::test]
async fn a_download_deleted_while_the_app_is_open_is_on_offer_and_downloaded_again() {
    let folder = scratch();
    let (offer, key) = offer_of(FILE);
    let updater = updater(folder.path(), vec![key]);
    updater.record(found(&offer)).await;
    updater.download_from(&Sends(FILE), QUICK).await;
    std::fs::remove_file(updater.file_of(&offer)).expect("deleted");
    assert_eq!(updater.install().await, Handed::Gone);
    let snapshot = updater.snapshot();
    assert_eq!(
        (snapshot.state, snapshot.percent, snapshot.file),
        (State::Available, 0, None)
    );
    assert_eq!(snapshot.offer, Some(offer));
    let again = updater.download_from(&Sends(FILE), QUICK).await;
    assert_eq!(again, Some(Outcome::Ok));
    assert_eq!(updater.snapshot().state, State::Ready);
}
