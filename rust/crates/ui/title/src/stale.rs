/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 23:46:58.445793
+ Revised: 	2026/12/27 23:46:58.445793
*/

//! Which seasons on a page are out of date, and which answer about one is the newest.

use std::collections::{BTreeMap, BTreeSet};

/// The seasons to ask for again, and the requests so far.
#[derive(Default)]
pub struct Stale {
    outdated: BTreeSet<i32>,
    /// The number of the last request.
    asked: u32,
    /// The number of the request each season on the page came from.
    taken: BTreeMap<i32, u32>,
}

impl Stale {
    /// `seasons` may say something else by now.
    pub fn mark(&mut self, seasons: impl IntoIterator<Item = i32>) {
        self.outdated.extend(seasons);
    }

    /// Whether `season` has to be asked for again. It is about to be, so the next one to ask hears no.
    pub fn renew(&mut self, season: i32) -> bool {
        self.outdated.remove(&season)
    }

    /// The number of a request that goes out now.
    pub const fn ask(&mut self) -> u32 {
        self.asked += 1;
        self.asked
    }

    /// Whether what is known of `season` was asked for after `number`.
    pub fn is_old(&self, season: i32, number: u32) -> bool {
        self.taken.get(&season).is_some_and(|taken| *taken > number)
    }

    /// `season` is now what `number` answered.
    pub fn take(&mut self, season: i32, number: u32) {
        self.taken.insert(season, number);
    }

    /// How many requests went out.
    #[cfg(test)]
    pub(super) const fn count(&self) -> u32 {
        self.asked
    }
}

#[cfg(test)]
mod tests {
    use super::Stale;

    #[test]
    fn a_season_out_of_date_is_asked_for_once() {
        let mut stale = Stale::default();
        stale.mark([1, 2]);
        assert!(stale.renew(1));
        assert!(!stale.renew(1), "it is on its way");
        assert!(stale.renew(2));
        assert!(!stale.renew(3));
    }

    /// One asked for in the language before can answer last.
    #[test]
    fn a_late_answer_does_not_replace_a_newer_one() {
        let mut stale = Stale::default();
        let (first, second) = (stale.ask(), stale.ask());
        assert!(!stale.is_old(1, first));
        stale.take(1, second);
        assert!(stale.is_old(1, first));
        assert!(!stale.is_old(1, second) && !stale.is_old(2, first));
    }
}
