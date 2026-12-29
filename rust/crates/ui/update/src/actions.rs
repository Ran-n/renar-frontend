/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:28.805519
+ Revised: 	2026/12/29 20:30:03.445215
*/

//! What starts a check and what an Update press does. Each wait runs beside the screens, and goes on when the
//! screen that asked is left.

use std::time::Duration;
use std::time::SystemTime;

use dioxus::prelude::*;
use renar_platform_api::Api;
use renar_platform_settings::Settings;
use renar_platform_update::install::can_install;
use renar_platform_update::{Handed, Notice, Outcome, State, Updater};
use renar_ui_shared::{Toasts, Words, outlive, unsent};

use crate::state::{ANNOUNCED, AUTOMATIC, Closed, Runs, SKIPPED, Updates};
use crate::wording::{clock, failure_text, handed_text, setup_failed_text};

/// Every start checks, however recent the last check was: this long after it, so the window comes first.
const FIRST_CHECK: Duration = Duration::from_secs(2);
const AFTER_AN_ANSWER: Duration = Duration::from_hours(1);
/// Also when a release has no file for this system yet: it may still be going up.
const AFTER_A_FAILURE: Duration = Duration::from_mins(15);
/// How often the clock is looked at while waiting: a phone that slept checks this soon after it wakes. Also how often a
/// computer whose checks are turned off looks whether they still are.
const LOOK: Duration = Duration::from_secs(15);
/// How long the app that closes to be updated waits for what is being saved. The setup waits for the app a minute
/// (`QUIT_WAIT` in crates/platform/update/src/install/windows/setup.rs).
const LAST_WRITES: Duration = Duration::from_secs(30);

/// How long to wait after a check that left `notice`.
fn wait_after(notice: Option<Notice>) -> Duration {
    match notice {
        Some(Notice::CheckFailed | Notice::NoBuild) => AFTER_A_FAILURE,
        _ => AFTER_AN_ANSWER,
    }
}

/// How much of `wait` is left since `asked`, by the clock on the wall: the one timers use stands still while a phone
/// sleeps. A clock that was set back ends the wait.
fn left(wait: Duration, asked: SystemTime, now: SystemTime) -> Duration {
    now.duration_since(asked)
        .map_or(Duration::ZERO, |gone| wait.saturating_sub(gone))
}

/// Waits `wait`, a time asleep included.
async fn pass(wait: Duration) {
    let asked = SystemTime::now();
    loop {
        let left = left(wait, asked, SystemTime::now());
        if left.is_zero() {
            return;
        }
        renar_platform_time::sleep(left.min(LOOK)).await;
    }
}

impl Updates {
    /// Finds this copy's updater and starts its checks: two seconds after the start and then every hour, sooner after
    /// a failure. Call it once, from the app's own component, whoever is or isn't signed in.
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
                self.keep_announcing(&updater).await;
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

    /// A phone's checks, for as long as the app runs.
    async fn keep_announcing(self, updater: &Updater) {
        pass(FIRST_CHECK).await;
        loop {
            self.announce(updater).await;
            pass(wait_after(updater.snapshot().notice)).await;
        }
    }

    /// One check of a phone: older downloads go, and the banner shows unless this version's was closed. Signed out, only
    /// a banner closed in this run counts: without the profile there is no other way to update.
    async fn announce(mut self, updater: &Updater) {
        let offer = updater.check_now().await;
        updater.cleanup();
        let Some(offer) = offer else {
            return;
        };
        let signed_in = consume_context::<Api>().has_session();
        let kept = signed_in.then(|| consume_context::<Settings>().get(ANNOUNCED));
        let closed = Closed {
            now: self.closed.peek().clone(),
            kept: kept.flatten(),
        };
        if !closed.has(&offer.version) {
            self.announced.set(true);
        }
    }

    /// A computer's checks, for as long as the app runs. While they are turned off nothing is asked, but
    /// whether they still are is looked at often, because they count for nothing once the reader signs out.
    async fn keep_checking(mut self, updater: &Updater) {
        let settings = consume_context::<Settings>();
        self.skipped.set(settings.get(SKIPPED));
        self.automatic.set(settings.get(AUTOMATIC).unwrap_or(true));
        pass(FIRST_CHECK).await;
        loop {
            let wait = self.check_for_the_wait(updater).await;
            pass(wait).await;
        }
    }

    /// One turn of a computer's checks: asks the feed unless the checks are turned off
    /// ([`Self::asks_by_itself`]), and says how long to wait before the next turn.
    async fn check_for_the_wait(self, updater: &Updater) -> Duration {
        if !self.asks_by_itself() {
            return LOOK;
        }
        updater.check_now().await;
        wait_after(updater.snapshot().notice)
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
            match updater.install().await {
                Handed::Closing => leave().await,
                handed => self.tell_handed(&handed),
            }
        }));
    }

    fn tell_handed(self, handed: &Handed) {
        let lang = consume_context::<Words>().lang();
        let toasts = consume_context::<Toasts>();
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

/// Ends the app once what the reader did is saved, a tap or a text not sent yet too: the setup waits for that, and opens
/// the app again when it is done.
async fn leave() {
    let (api, settings) = (consume_context::<Api>(), consume_context::<Settings>());
    unsent().settle(&api, LAST_WRITES).await;
    settings.flush();
    std::process::exit(0);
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

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_failure_and_a_release_still_going_up_are_asked_again_sooner() {
        assert_eq!(wait_after(None), Duration::from_hours(1));
        assert_eq!(wait_after(Some(Notice::Unsigned)), Duration::from_hours(1));
        for soon in [Notice::CheckFailed, Notice::NoBuild] {
            assert_eq!(wait_after(Some(soon)), Duration::from_mins(15));
        }
    }

    #[test]
    fn a_time_asleep_counts_and_a_clock_set_back_doesnt_wait_forever() {
        let asked = SystemTime::now();
        let hour = Duration::from_hours(1);
        assert_eq!(left(hour, asked, asked), hour);
        assert_eq!(left(hour, asked, asked + hour / 4), hour * 3 / 4);
        assert_eq!(left(hour, asked, asked + hour * 9), Duration::ZERO);
        assert_eq!(left(hour, asked, asked - hour), Duration::ZERO);
    }
}
