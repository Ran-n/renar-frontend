/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:08.195678
+ Revised: 	2026/12/29 21:51:38.340506
*/

//! When the last code went out, and to whom: what lets the screen take up a code sent from another screen or by an
//! earlier run. The address is kept in the system's secret store, the time with the settings; this run remembers both by
//! itself, as a store may refuse.

use renar_platform_time::{SystemTime, UNIX_EPOCH};
use std::cell::RefCell;

use renar_platform_settings::Settings;
use renar_platform_vault::Secret;

/// Seconds since 1970, a whole number (Flet's had a fraction under another name).
pub(super) const SENT_AT: &str = "renar.confirm_code_sent";
const OWNER: Secret = Secret("confirm-code");
/// How long the server accepts a code.
const LASTS: u64 = 15 * 60;
/// The shortest wait before asking for another. The server's own limit is wider.
const PAUSE: u64 = 60;

thread_local! {
    /// The last code this run sent. Screens live on one thread.
    static LAST: RefCell<Option<Stamp>> = const { RefCell::new(None) };
}

/// A code that went out.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Stamp {
    pub(super) at: u64,
    pub(super) owner: String,
}

impl Stamp {
    pub(super) fn new(at: u64, owner: &str) -> Self {
        Self {
            at,
            owner: normal(owner),
        }
    }

    /// When it went out, if it is `owner`'s.
    pub(super) fn found_by(&self, owner: &str) -> Option<u64> {
        (normal(owner) == self.owner).then_some(self.at)
    }
}

/// As the server compares addresses and names.
pub fn normal(name: &str) -> String {
    name.trim().to_lowercase()
}

/// Now, in seconds since 1970.
pub fn now() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_or(0, |since| since.as_secs())
}

/// The last code sent, if this device knows of one.
pub fn last(settings: &Settings) -> Option<Stamp> {
    LAST.with_borrow(Clone::clone).or_else(|| kept(settings))
}

/// The one an earlier run kept.
fn kept(settings: &Settings) -> Option<Stamp> {
    let at = settings.get(SENT_AT)?;
    let owner = OWNER.load().unwrap_or_else(|error| {
        tracing::warn!(%error, "could not read whom the last code went to");
        None
    })?;
    Some(Stamp { at, owner })
}

/// Remembers that a code was sent just now, for this run and the next.
pub(super) fn save(settings: &Settings, stamp: &Stamp) {
    LAST.set(Some(stamp.clone()));
    if cfg!(test) {
        return settings.set(SENT_AT, &stamp.at); // the store is this computer's own
    }
    if let Err(error) = OWNER.save(&stamp.owner) {
        tracing::warn!(%error, "could not save whom the code went to: the next start won't know of it");
        return;
    }
    settings.set(SENT_AT, &stamp.at);
}

/// The last code can't be entered any more: used, void, or its account signed out.
pub fn forget(settings: &Settings) {
    LAST.set(None);
    if settings.get::<u64>(SENT_AT).is_none() {
        return;
    }
    settings.remove(SENT_AT);
    if let Err(error) = OWNER.forget() {
        tracing::warn!(%error, "could not forget whom the last code went to");
    }
}

/// The code this screen waits for.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct Waiting {
    /// When it went out; `None` when nothing tells.
    pub(super) sent: Option<u64>,
    /// The server will accept it no more.
    pub(super) spent: bool,
}

impl Waiting {
    /// For a code sent at `sent`.
    pub(super) const fn since(sent: Option<u64>) -> Self {
        Self { sent, spent: false }
    }

    /// Whether entering it can work at `now`.
    pub(super) fn is_live(self, now: u64) -> bool {
        !self.spent && self.sent.is_some_and(|sent| now < sent + LASTS)
    }

    /// Seconds until another may be asked for.
    pub(super) fn pause(self, now: u64) -> u64 {
        // a clock set back would make the wait endless
        self.sent
            .map_or(0, |sent| (sent + PAUSE).saturating_sub(now).min(PAUSE))
    }
}

#[cfg(test)]
mod tests {
    use renar_platform_settings::Settings;

    use super::{SENT_AT, Stamp, Waiting, forget, last, save};

    #[test]
    fn a_code_sent_by_this_run_is_known_without_the_store() {
        let settings = Settings::default();
        let stamp = Stamp::new(5, "reader@example.org");
        save(&settings, &stamp);
        settings.remove(SENT_AT); // as if nothing had been kept
        assert_eq!(last(&settings), Some(stamp));
        forget(&settings);
        assert_eq!(last(&settings), None);
    }

    #[test]
    fn a_code_is_found_by_its_owner_however_it_is_written() {
        let stamp = Stamp::new(5, "Reader@Example.org ");
        assert_eq!(stamp.found_by(" reader@example.org"), Some(5));
        assert_eq!(stamp.found_by("reader"), None);
    }

    #[test]
    fn a_code_lasts_fifteen_minutes_and_another_waits_one() {
        let waiting = Waiting::since(Some(1000));
        assert!(waiting.is_live(1899) && !waiting.is_live(1900));
        assert_eq!([1000, 1059, 1060].map(|now| waiting.pause(now)), [60, 1, 0]);
        assert_eq!(waiting.pause(10), 60, "a clock set back");
        let spent = Waiting {
            spent: true,
            ..waiting
        };
        assert!(!spent.is_live(1001));
        assert_eq!(
            spent.pause(1001),
            59,
            "a refused code doesn't hurry the next"
        );
        assert!(!Waiting::default().is_live(0));
        assert_eq!(Waiting::default().pause(0), 0);
    }
}
