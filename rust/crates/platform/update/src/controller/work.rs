/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:27.063115
+ Revised: 	2026/12/28 09:31:13.979073
*/

//! What an Update press sets off: the download, its end, and the hand-over to the system's installer.

use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, PoisonError};

use super::files::verdict_of;
use super::{Feed, Snapshot, State, Updater};
use crate::download::{Limits, Outcome, Run, ServerFile, Source, Stop, WebFile, fetch};
use crate::install::{self, Handed};
use crate::release::Offer;
use crate::verify::Verdict;

impl Updater {
    /// Downloads the offered release and checks it. `None`, and nothing happens, unless an update is on offer and
    /// no download runs already: a second press does nothing.
    pub async fn download(&self) -> Option<Outcome> {
        let offer = self.snapshot().offer?;
        match &self.0.feed {
            Feed::Server { api, .. } => {
                let source = ServerFile {
                    api: api.clone(),
                    address: offer.address.clone(),
                };
                self.download_from(&source, Limits::RELEASE).await
            }
            Feed::Forges { client } => {
                let source = WebFile {
                    client: client.clone(),
                    address: offer.address.clone(),
                };
                self.download_from(&source, Limits::RELEASE).await
            }
        }
    }

    /// Claims the download: the offer and a fresh cancel switch, or `None` when there is nothing to start.
    fn begin(&self) -> Option<(Offer, Arc<AtomicBool>)> {
        let mut claimed = None;
        self.change(|held| {
            let Some(offer) = held.snapshot.offer.clone() else {
                return;
            };
            if held.snapshot.state != State::Available {
                return;
            }
            held.snapshot.state = State::Downloading;
            held.snapshot.percent = 0;
            claimed = Some(offer);
        });
        let offer = claimed?;
        let cancel = Arc::new(AtomicBool::new(false));
        let mut current = self.0.cancel.lock().unwrap_or_else(PoisonError::into_inner);
        *current = Arc::clone(&cancel);
        Some((offer, cancel))
    }

    pub(crate) async fn download_from(
        &self,
        source: &impl Source,
        limits: Limits,
    ) -> Option<Outcome> {
        let (offer, cancel) = self.begin()?;
        let part = self.part_of(&offer);
        let run = Run {
            part: &part,
            expected: offer.size,
            cancel: &cancel,
            limits,
        };
        let fetched = fetch(source, &run, &mut |percent| self.set_percent(percent)).await;
        let outcome = match fetched {
            Ok(()) => self.finish(&offer).await,
            Err(stop) => stopped(&offer, &stop),
        };
        if outcome != Outcome::Ok {
            self.offer_again();
        }
        Some(outcome)
    }

    /// Back to where the next Update downloads the release: there is no file of it to install.
    fn offer_again(&self) {
        self.change(|held| {
            held.snapshot = Snapshot {
                state: State::Available,
                percent: 0,
                file: None,
                ..held.snapshot.clone()
            };
        });
    }

    fn set_percent(&self, percent: u8) {
        if self.snapshot().percent != percent {
            self.change(|held| held.snapshot.percent = percent);
        }
    }

    /// Checks the whole `.part` and gives it its name: only a verified file has one. A file that isn't the signed
    /// release is deleted.
    async fn finish(&self, offer: &Offer) -> Outcome {
        let (part, file) = (self.part_of(offer), self.file_of(offer));
        let outcome = match verdict_of(offer, &part, &self.0.keys).await {
            Ok((Verdict::Intact, _)) => match std::fs::rename(&part, &file) {
                Ok(()) => Outcome::Ok,
                Err(error) => {
                    tracing::error!(%error, "the verified update couldn't be given its name");
                    return Outcome::Failed;
                }
            },
            Ok((verdict, problem)) => {
                let problem = problem.unwrap_or_default();
                tracing::error!(version = %offer.version, %problem, "the downloaded update is not the signed release");
                if verdict == Verdict::Damaged {
                    Outcome::Damaged
                } else {
                    Outcome::Unsigned
                }
            }
            Err(error) => {
                tracing::error!(%error, "the downloaded update couldn't be read");
                return Outcome::Failed;
            }
        };
        if outcome == Outcome::Ok {
            tracing::info!(version = %offer.version, "update downloaded and verified");
            self.change(|held| {
                held.snapshot.state = State::Ready;
                held.snapshot.percent = 100;
                held.snapshot.file = Some(file);
            });
        } else if let Err(error) = std::fs::remove_file(&part) {
            tracing::warn!(%error, "the refused download couldn't be deleted");
        }
        outcome
    }

    /// The app is closing: stops a running download at its next piece. Its `.part` is kept, so the next Update asks
    /// only for the missing bytes.
    pub fn cancel(&self) {
        let cancel = self.0.cancel.lock().unwrap_or_else(PoisonError::into_inner);
        cancel.store(true, Ordering::SeqCst);
    }

    /// Hands the verified file to the system's installer. A second press while Windows still asks the user for
    /// administrator rights does nothing.
    pub async fn install(&self) -> Handed {
        if !self.begin_handing() {
            return Handed::Busy;
        }
        let handed = self.hand_over().await;
        self.0.handing.store(false, Ordering::SeqCst);
        handed
    }

    /// Claims the hand-over; false when one is under way. A clean-up in its middle is waited for.
    pub(super) fn begin_handing(&self) -> bool {
        let _held = self.held();
        !self.0.handing.swap(true, Ordering::SeqCst)
    }

    /// The version whose setup stopped before it finished, when this start is the first since; told once.
    pub async fn stopped_setup(&self) -> Option<String> {
        install::stopped_setup(self.0.folder.clone()).await
    }

    async fn hand_over(&self) -> Handed {
        let snapshot = self.snapshot();
        let (State::Ready, Some(file), Some(offer)) =
            (snapshot.state, snapshot.file, snapshot.offer)
        else {
            return Handed::Error("no verified update is waiting".into());
        };
        if matches!(file.try_exists(), Ok(false)) {
            tracing::warn!(version = %offer.version, "the downloaded update was deleted: it is on offer again");
            self.offer_again();
            return Handed::Gone;
        }
        let handed = install::hand_over(file, offer).await;
        if handed == Handed::Closing {
            self.change(|held| held.snapshot.state = State::Installing);
        }
        handed
    }
}

/// Why a download stopped, for the log, and what the screen is told. The `.part` is kept in each case.
fn stopped(offer: &Offer, stop: &Stop) -> Outcome {
    let version = &offer.version;
    match stop {
        Stop::Cancelled => {
            tracing::info!(%version, "update download stopped; its part is kept");
            Outcome::Cancelled
        }
        Stop::TimedOut => {
            tracing::warn!(%version, "update download stopped: not finished after 30 minutes; its part is kept");
            Outcome::TimedOut
        }
        Stop::TooLarge => {
            tracing::error!(%version, "update not downloaded: larger than 200 MiB");
            Outcome::TooLarge
        }
        Stop::NotHttps => {
            tracing::error!(%version, "update not downloaded: an address isn't https");
            Outcome::NotHttps
        }
        Stop::Failed(reason) => {
            tracing::error!(%version, %reason, "downloading the update failed; its part is kept");
            Outcome::Failed
        }
    }
}
