/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:08.195678
+ Revised: 	2026/12/28 05:51:17.601004
*/

//! When the last code went out, and to whom: what lets the screen take up a code sent from another screen or by an
//! earlier run. The address is kept in the system's secret store, the time with the settings.

use std::time::{SystemTime, UNIX_EPOCH};

use renar_platform_settings::Settings;
use renar_platform_vault::Secret;

/// Seconds since 1970, a whole number (Flet's had a fraction under another name).
pub(super) const SENT_AT: &str = "renar.confirm_code_sent";
const OWNERS: Secret = Secret("confirm-code");
/// Between the owners of one code: no address or username has a line break.
const BETWEEN: char = '\n';
/// How long the server accepts a code.
const LASTS: u64 = 15 * 60;
/// The shortest wait before asking for another. The server's own limit is wider.
const PAUSE: u64 = 60;

/// A code that went out.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Stamp {
    pub(super) at: u64,
    pub(super) owners: String,
}

impl Stamp {
    pub(super) fn new(at: u64, owners: &[String]) -> Self {
        let owners: Vec<_> = owners.iter().map(|owner| normal(owner)).collect();
        Self {
            at,
            owners: owners.join(&BETWEEN.to_string()),
        }
    }

    /// When it went out, if one of `owners` is its.
    pub(super) fn found_by(&self, owners: &[String]) -> Option<u64> {
        let mut own = self.owners.split(BETWEEN);
        own.any(|own| owners.iter().any(|owner| normal(owner) == own))
            .then_some(self.at)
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
    let at = settings.get(SENT_AT)?;
    let owners = OWNERS.load().unwrap_or_else(|error| {
        tracing::warn!(%error, "could not read whom the last code went to");
        None
    })?;
    Some(Stamp { at, owners })
}

/// Remembers that a code was sent just now, for this run and the next.
pub(super) fn save(settings: &Settings, stamp: &Stamp) {
    if cfg!(test) {
        return settings.set(SENT_AT, &stamp.at); // the store is this computer's own
    }
    if let Err(error) = OWNERS.save(&stamp.owners) {
        tracing::warn!(%error, "could not save whom the code went to: the next start asks for a new one");
        return;
    }
    settings.set(SENT_AT, &stamp.at);
}

/// The last code can't be entered any more: used, void, or its account signed out.
pub fn forget(settings: &Settings) {
    if settings.get::<u64>(SENT_AT).is_none() {
        return;
    }
    settings.remove(SENT_AT);
    if let Err(error) = OWNERS.forget() {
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
    use super::{Stamp, Waiting};

    #[test]
    fn a_code_is_found_by_any_of_its_owners_however_they_are_written() {
        let stamp = Stamp::new(5, &["Reader@Example.org ".into(), "reader".into()]);
        assert_eq!(stamp.found_by(&["reader@example.org".into()]), Some(5));
        assert_eq!(stamp.found_by(&["x".into(), " READER".into()]), Some(5));
        assert_eq!(stamp.found_by(&["read".into()]), None);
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
