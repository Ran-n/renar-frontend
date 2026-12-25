/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:28.805519
+ Revised: 	2026/12/25 14:19:28.805519
*/

//! What starts a check and what an Update press does. Each wait runs beside the screens, and goes on when the
//! screen that asked is left.

use std::time::Duration;

use dioxus::prelude::*;
use renar_platform_api::Api;
use renar_platform_settings::Settings;
use renar_platform_update::install::can_install;
use renar_platform_update::{Handed, Outcome, State, Updater};
use renar_ui_shared::{Toasts, Words, outlive};

use crate::state::{ANNOUNCED, AUTOMATIC, Runs, SKIPPED, Updates};
use crate::wording::{clock, failure_text, handed_text, setup_failed_text};

/// A computer's first check waits this long, so it doesn't compete with the start.
const FIRST_CHECK: Duration = Duration::from_mins(1);
const AFTER_AN_ANSWER: Duration = Duration::from_hours(24);
const AFTER_A_FAILURE: Duration = Duration::from_hours(1);

impl Updates {
    /// Finds this copy's updater and starts its checks: a phone asks at once, a computer a minute later and then
    /// once a day. Call it once, from the app's own component, whoever is or isn't signed in.
    pub fn start(mut self) {
        spawn(async move {
            self.build.set(renar_platform_update::installed_build());
            let Some(updater) = renar_platform_update::for_this_copy(&consume_context::<Api>())
            else {
                return;
            };
            self.updater.set(Some(updater.clone()));
            spawn(self.follow(updater.clone()));
            if updater.is_phone() {
                self.copy.set(Runs::Phone);
                self.announce(&updater).await;
            } else {
                self.copy.set(Runs::Computer);
                let stopped = updater.stopped_setup().await;
                self.stopped.set(stopped);
                self.keep_checking(&updater).await;
            }
        });
    }

    /// Copies each new state into the signal the screens read.
    async fn follow(mut self, updater: Updater) {
        let mut news = updater.watch();
        loop {
            let snapshot = news.borrow_and_update().clone();
            if *self.snapshot.peek() != snapshot {
                self.snapshot.set(snapshot);
            }
            if news.changed().await.is_err() {
                return;
            }
        }
    }

    /// A phone's check at the start: older downloads go, and the banner shows unless this version's was closed.
    async fn announce(mut self, updater: &Updater) {
        let offer = updater.check().await;
        updater.cleanup();
        let Some(offer) = offer else {
            return;
        };
        let closed: Option<String> = consume_context::<Settings>().get(ANNOUNCED);
        if closed.as_deref() != Some(offer.version.as_str()) {
            self.announced.set(true);
        }
    }

    /// A computer's checks, for as long as the app runs. While they are turned off nothing is asked, and the
    /// setting is read again in an hour.
    async fn keep_checking(mut self, updater: &Updater) {
        let settings = consume_context::<Settings>();
        self.skipped.set(settings.get(SKIPPED));
        self.automatic.set(settings.get(AUTOMATIC).unwrap_or(true));
        tokio::time::sleep(FIRST_CHECK).await;
        loop {
            let wait = self.check_for_the_wait(updater).await;
            tokio::time::sleep(wait).await;
        }
    }

    /// One turn of a computer's checks: asks the feed unless the checks are turned off, and says how long to
    /// wait before the next turn.
    async fn check_for_the_wait(self, updater: &Updater) -> Duration {
        if !*self.automatic.peek() {
            return AFTER_A_FAILURE;
        }
        updater.check_now().await;
        if updater.snapshot().notice == Some(renar_platform_update::Notice::CheckFailed) {
            AFTER_A_FAILURE
        } else {
            AFTER_AN_ANSWER
        }
    }

    /// The version row came into view: a phone asks again, at most once in ten minutes.
    pub fn look(self) {
        if *self.copy.peek() != Runs::Phone {
            return;
        }
        if let Some(updater) = self.updater() {
            drop(outlive(async move { updater.check().await }));
        }
    }

    /// "Check now": asks the feed at once, and says so when nothing newer came of it.
    pub fn check_now(mut self) {
        let Some(updater) = self.updater() else {
            return;
        };
        if *self.checking.peek() {
            return;
        }
        self.checking.set(true);
        drop(outlive(async move {
            let offer = updater.check_now().await;
            self.checking.set(false);
            let snapshot = updater.snapshot();
            if offer.is_some() || snapshot.notice.is_some() {
                return; // the row says the rest
            }
            let words = consume_context::<Words>();
            let time = snapshot.answered.map(clock).unwrap_or_default();
            let line = renar_model_i18n::fill(
                words.tr("Up to date. Checked at {time}."),
                &[("time", &time)],
            );
            consume_context::<Toasts>().say(line);
        }));
    }

    /// An Update press: installs a verified download, or downloads first. A phone then installs at once; a computer
    /// waits for "Update and restart", because installing closes the app. A portable copy is sent to the releases'
    /// page before anything is downloaded: it has no installer.
    pub fn update(mut self) {
        let Some(updater) = self.updater() else {
            return;
        };
        self.notes.set(false);
        if !can_install() {
            let lang = consume_context::<Words>().lang();
            consume_context::<Toasts>().complain(setup_failed_text(lang));
            return;
        }
        let was_ready = updater.snapshot().state == State::Ready;
        drop(outlive(async move {
            if !downloaded(&updater).await || !(was_ready || updater.is_phone()) {
                return;
            }
            let handed = updater.install().await;
            self.tell_handed(&handed);
        }));
    }

    fn tell_handed(self, handed: &Handed) {
        let lang = consume_context::<Words>().lang();
        let toasts = consume_context::<Toasts>();
        if *handed == Handed::Closing {
            // the setup waits for this copy to end, and opens the app again when it is done
            std::process::exit(0);
        }
        if *self.copy.peek() == Runs::Computer && matches!(handed, Handed::Error(_)) {
            toasts.complain(setup_failed_text(lang));
            return;
        }
        match handed_text(handed, lang) {
            Some((text, true)) => toasts.complain(text),
            Some((text, false)) => toasts.say(text),
            None => {}
        }
    }

    /// Stops a running download; what it fetched is kept for the next try.
    pub fn cancel(self) {
        if let Some(updater) = self.updater() {
            updater.cancel();
        }
    }
}

/// Whether a verified download is there to install: one already is, or it was fetched now. A failed fetch is
/// told to the reader.
async fn downloaded(updater: &Updater) -> bool {
    if updater.snapshot().state == State::Ready {
        return true;
    }
    let outcome = updater.download().await;
    tell_failure(outcome);
    outcome == Some(Outcome::Ok)
}

fn tell_failure(outcome: Option<Outcome>) {
    let lang = consume_context::<Words>().lang();
    if let Some(text) = outcome.and_then(|outcome| failure_text(outcome, lang)) {
        consume_context::<Toasts>().complain(text);
    }
}
