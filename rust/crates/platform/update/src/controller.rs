/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:26.893323
+ Revised: 	2026/12/27 23:00:17.945336
*/

//! The updater's state, one per run of the app, so a download goes on when the screen that started it is left and
//! shows how far it is when a screen opens again. The screens draw its [`Snapshot`] and call its actions; it draws
//! nothing.

mod files;
mod state;
#[cfg(test)]
mod tests;
mod work;

use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};
use std::time::{Duration, Instant, SystemTime};

use tokio::sync::watch;

pub use state::{Feed, Snapshot, State};

pub use crate::feed::backend::Device;
pub use crate::feed::{Checked, Notice};
use crate::feed::{backend, forges};
use crate::release::Offer;
use crate::signature::PublicKey;

/// How long a check's answer is used before the feed is asked again, unless the reader asks.
pub const CHECK_TTL: Duration = Duration::from_mins(10);

#[derive(Default)]
struct Held {
    snapshot: Snapshot,
    /// The last check, answered or not: it sets the age of what is known.
    checked_at: Option<Instant>,
    /// A check was answered: only then may older downloads be deleted.
    checked_ok: bool,
}

struct Inner {
    feed: Feed,
    folder: PathBuf,
    keys: Vec<PublicKey>,
    held: Mutex<Held>,
    news: watch::Sender<Snapshot>,
    /// Stops the running download; each download gets a fresh one.
    cancel: Mutex<Arc<AtomicBool>>,
    /// A verified file is being handed to the installer.
    handing: AtomicBool,
}

/// The run's updater. Cheap to clone.
#[derive(Clone)]
pub struct Updater(Arc<Inner>);

impl Updater {
    /// An updater for the copy at version `current` that asks `feed`, keeps its downloads in `folder` and trusts
    /// `keys`.
    #[must_use]
    pub fn new(feed: Feed, current: &str, folder: PathBuf, keys: Vec<PublicKey>) -> Self {
        let snapshot = Snapshot {
            current: current.to_owned(),
            ..Snapshot::default()
        };
        let (news, _) = watch::channel(snapshot.clone());
        let held = Mutex::new(Held {
            snapshot,
            ..Held::default()
        });
        let cancel = Mutex::default();
        Self(Arc::new(Inner {
            feed,
            folder,
            keys,
            held,
            news,
            cancel,
            handing: AtomicBool::new(false),
        }))
    }

    fn held(&self) -> MutexGuard<'_, Held> {
        self.0.held.lock().unwrap_or_else(PoisonError::into_inner)
    }

    /// The state now.
    #[must_use]
    pub fn snapshot(&self) -> Snapshot {
        self.held().snapshot.clone()
    }

    /// Every later state, as it changes.
    #[must_use]
    pub fn watch(&self) -> watch::Receiver<Snapshot> {
        self.0.news.subscribe()
    }

    /// Whether this copy is a phone's, which asks the reader's server.
    #[must_use]
    pub fn is_phone(&self) -> bool {
        matches!(self.0.feed, Feed::Server { .. })
    }

    /// Whether a verified file is being handed to the installer. It begins only under the state's lock, so while that is
    /// held the answer stays true to it.
    fn is_handing(&self) -> bool {
        self.0.handing.load(Ordering::SeqCst)
    }

    /// Changes the state and tells whoever watches.
    fn change(&self, change: impl FnOnce(&mut Held)) {
        let snapshot = {
            let mut held = self.held();
            change(&mut held);
            held.snapshot.clone()
        };
        self.0.news.send_replace(snapshot);
    }

    /// The update on offer, asking the feed at most once in ten minutes ([`Self::check_now`] asks at once).
    pub async fn check(&self) -> Option<Offer> {
        let fresh = {
            let held = self.held();
            let fresh = held.checked_at.is_some_and(|at| at.elapsed() < CHECK_TTL);
            fresh.then(|| held.snapshot.offer.clone())
        };
        match fresh {
            Some(offer) => offer,
            None => self.check_now().await,
        }
    }

    /// Asks the feed at once. A failure is logged and leaves what was known: a check in the background isn't worth
    /// an error on screen.
    pub async fn check_now(&self) -> Option<Offer> {
        let answer = match &self.0.feed {
            Feed::Server { api, device } => match backend::latest(api, device.abi).await {
                Ok(release) => Some(backend::judge(release.as_ref(), device, &self.0.keys)),
                Err(error) => {
                    tracing::warn!(%error, platform = %device.abi.platform(), "the update check failed");
                    None
                }
            },
            Feed::Forges { client } => {
                let Snapshot { current, offer, .. } = self.snapshot();
                let known = offer.as_ref().map(|offer| offer.version.as_str());
                forges::check(client, &current, known, &self.0.keys).await
            }
        };
        match answer {
            Some(checked) => {
                let offer = self.record(checked).await;
                // the check has named the newest release: the downloads of older ones go now
                self.cleanup();
                offer
            }
            None => self.record_failure(),
        }
    }

    /// Keeps a failed check's time, so the next ten minutes use what is known, and says that it failed. The known
    /// release and state stay as they were.
    pub(crate) fn record_failure(&self) -> Option<Offer> {
        self.change(|held| {
            held.checked_at = Some(Instant::now());
            held.snapshot.notice = Some(Notice::CheckFailed);
        });
        self.snapshot().offer
    }

    /// Keeps what a check found: the offer, and that it is ready when a verified download from an earlier run is on
    /// disk.
    pub(crate) async fn record(&self, checked: Checked) -> Option<Offer> {
        let on_disk = match &checked.offer {
            Some(offer) => self.verified_file(offer).await,
            None => None,
        };
        let mut kept = None;
        self.change(|held| {
            held.checked_at = Some(Instant::now());
            held.checked_ok = true;
            held.snapshot.answered = Some(SystemTime::now());
            let working = matches!(held.snapshot.state, State::Downloading | State::Installing);
            if working || self.is_handing() {
                // the work under way is for the release it began with; a later check picks up a newer one
                kept = Some(held.snapshot.offer.clone());
                return;
            }
            let snapshot = &mut held.snapshot;
            snapshot.state = match (&checked.offer, &on_disk) {
                (Some(_), Some(_)) => State::Ready,
                (Some(_), None) => State::Available,
                (None, _) => State::Idle,
            };
            snapshot.percent = if on_disk.is_some() { 100 } else { 0 };
            snapshot.file = on_disk;
            snapshot.notice = checked.notice;
            snapshot.newest = checked.newest;
            snapshot.offer.clone_from(&checked.offer);
        });
        kept.unwrap_or(checked.offer)
    }
}
