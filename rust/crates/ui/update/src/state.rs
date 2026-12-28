/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:29.018483
+ Revised: 	2026/12/28 08:18:32.225871
*/

//! The update as the screens share it: the updater's state copied into signals, and what the reader chose.

use dioxus::prelude::*;
use renar_platform_api::Api;
use renar_platform_settings::Settings;
use renar_platform_update::{Snapshot, State, Updater};
use renar_ui_shared::Nav;

/// Where the version whose banner the reader closed is kept, under the released app's key.
pub const ANNOUNCED: &str = "update_announced_version";
/// Where a computer's copy keeps the version the reader skips.
pub const SKIPPED: &str = "update_skipped_version";
/// Where a computer's copy keeps whether it checks by itself.
pub const AUTOMATIC: &str = "update_check_automatically";

/// Which updater this copy runs, as far as the screens care.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum Runs {
    /// None: a store's copy, one built from source, or one not asked about yet.
    #[default]
    Other,
    /// A phone's downloaded copy.
    Phone,
    /// A released computer's copy.
    Computer,
}

/// The versions whose banner a phone's reader closed.
#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct Closed {
    /// In this run.
    pub now: Option<String>,
    /// For good.
    pub kept: Option<String>,
}

impl Closed {
    /// Whether the banner of `version` was closed.
    #[must_use]
    pub fn has(&self, version: &str) -> bool {
        [&self.now, &self.kept]
            .into_iter()
            .any(|closed| closed.as_deref() == Some(version))
    }
}

/// What decides whether the banner shows.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Shown<'a> {
    /// Which updater runs.
    pub copy: Runs,
    /// How far the update is.
    pub state: State,
    /// The offered version.
    pub version: Option<&'a str>,
    /// A phone: the check at the start found a version whose banner wasn't closed yet.
    pub announced: bool,
    /// The version whose banner was closed in this run.
    pub closed: Option<&'a str>,
    /// A computer: the version the reader skips.
    pub skipped: Option<&'a str>,
    /// Nobody is signed in: the profile, where a skipped version is offered again, can't be opened.
    pub signed_out: bool,
}

/// Whether the banner shows. A phone's shows from the start's check until its ✕, a computer's whenever a version
/// that is neither skipped nor closed is offered. Signed out, a skipped one shows too: there is no other way to update.
#[must_use]
pub fn banner_shows(shown: Shown) -> bool {
    let Some(version) = shown.version else {
        return false;
    };
    match shown.copy {
        Runs::Other => false,
        Runs::Phone => shown.announced,
        Runs::Computer => {
            shown.state != State::Idle
                && (shown.signed_out || shown.skipped != Some(version))
                && shown.closed != Some(version)
        }
    }
}

/// Whether the banner says that the last setup stopped (`stopped` is its version) instead of what is on offer: until
/// its ✕, and not while a download or its install is under way.
#[must_use]
pub fn stopped_shows(stopped: Option<&str>, state: State) -> bool {
    stopped.is_some() && matches!(state, State::Idle | State::Available)
}

/// The update, shared through the context.
#[derive(Clone, Copy, PartialEq)]
pub struct Updates {
    pub(crate) updater: CopyValue<Option<Updater>>,
    /// The updater's state.
    pub snapshot: Signal<Snapshot>,
    /// Which updater runs.
    pub copy: Signal<Runs>,
    /// Android's build number of the installed copy.
    pub build: Signal<Option<u64>>,
    /// Whether the reader's own check is under way.
    pub checking: Signal<bool>,
    /// Whether the release notes are open.
    pub notes: Signal<bool>,
    pub(crate) announced: Signal<bool>,
    pub(crate) closed: Signal<Option<String>>,
    /// The version whose setup stopped before it finished, until the reader closes the word of it (a computer).
    pub(crate) stopped: Signal<Option<String>>,
    /// The version a computer's copy skips.
    pub skipped: Signal<Option<String>>,
    /// Whether a computer's copy checks by itself.
    pub automatic: Signal<bool>,
}

impl Updates {
    /// Nothing known yet. Call it inside the app's own component: its state lives as long as that.
    #[must_use]
    pub fn new() -> Self {
        Self {
            updater: CopyValue::new(None),
            snapshot: Signal::new(Snapshot::default()),
            copy: Signal::new(Runs::Other),
            build: Signal::new(None),
            checking: Signal::new(false),
            notes: Signal::new(false),
            announced: Signal::new(false),
            closed: Signal::new(None),
            stopped: Signal::new(None),
            skipped: Signal::new(None),
            automatic: Signal::new(true),
        }
    }

    /// The run's updater, once it is there.
    pub(crate) fn updater(self) -> Option<Updater> {
        self.updater.cloned()
    }

    /// Whether the banner shows; the caller is redrawn when that changes.
    #[must_use]
    pub fn banner(self) -> bool {
        let snapshot = self.snapshot.read();
        let (closed, skipped) = (self.closed.read(), self.skipped.read());
        banner_shows(Shown {
            copy: (self.copy)(),
            state: snapshot.state,
            version: snapshot.offer.as_ref().map(|offer| offer.version.as_str()),
            announced: (self.announced)(),
            closed: closed.as_deref(),
            skipped: skipped.as_deref(),
            signed_out: consume_context::<Nav>().is_signed_out(),
        })
    }

    /// Whether a computer's copy asks for a new version by itself now: unless the reader turned that off, which counts
    /// only while they are signed in, because the switch and "Check now" are in the profile.
    pub(crate) fn asks_by_itself(self) -> bool {
        *self.automatic.peek() || consume_context::<Nav>().is_signed_out()
    }

    /// The version whose setup stopped, while the banner tells it.
    #[must_use]
    pub fn stopped_setup(self) -> Option<String> {
        let stopped = self.stopped.read();
        let shows = stopped_shows(stopped.as_deref(), self.snapshot.read().state);
        stopped.clone().filter(|_| shows)
    }

    /// The ✕ of the word that a setup stopped.
    pub fn close_stopped(mut self) {
        self.stopped.set(None);
    }

    /// The banner's ✕. A signed-in phone remembers the version, so its banner comes back only for a newer one. A
    /// computer, and a phone that is signed out and has no other way to update, hide it until the app next starts.
    pub fn close(mut self) {
        let Some(version) = self
            .snapshot
            .peek()
            .offer
            .as_ref()
            .map(|offer| offer.version.clone())
        else {
            return;
        };
        self.announced.set(false);
        if *self.copy.peek() == Runs::Phone && consume_context::<Api>().has_session() {
            consume_context::<Settings>().set(ANNOUNCED, &version);
        }
        self.closed.set(Some(version));
    }

    /// Skips the offered version: no banner for it until [`Self::stop_skipping`].
    pub fn skip(mut self) {
        let version = self
            .snapshot
            .peek()
            .offer
            .as_ref()
            .map(|offer| offer.version.clone());
        if let Some(version) = &version {
            consume_context::<Settings>().set(SKIPPED, version);
        }
        self.skipped.set(version);
    }

    /// Offers the skipped version again.
    pub fn stop_skipping(mut self) {
        consume_context::<Settings>().remove(SKIPPED);
        self.skipped.set(None);
    }

    /// Turns a computer's own checks off when they are on, and on when they are off.
    pub fn flip_automatic(mut self) {
        let on = !*self.automatic.peek();
        consume_context::<Settings>().set(AUTOMATIC, &on);
        self.automatic.set(on);
    }
}

impl Default for Updates {
    fn default() -> Self {
        Self::new()
    }
}

#[cfg(test)]
mod tests;
