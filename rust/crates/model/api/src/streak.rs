/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 16:14:45.729963
+ Revised: 	2026/12/27 17:12:55.555609
*/

//! The days behind the daily streak. Only the Rust server has them, so `wire.rs`, which is written from the Python
//! server's schema, doesn't.

use jiff::civil::Date;
use serde::Deserialize;

/// Some days of the reader's history.
#[derive(Debug, Clone, Default, PartialEq, Eq, Deserialize)]
pub struct StreakHistory {
    /// Whether anything was watched before them.
    pub earlier: bool,
    /// Those with something on them, in order.
    pub days: Vec<StreakDay>,
}

/// One of them.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Deserialize)]
pub struct StreakDay {
    /// Which.
    pub day: Date,
    /// How many lines the diary has on it.
    pub watched: u32,
    /// Whether it counts for the daily streak.
    pub counts: bool,
}

impl StreakHistory {
    /// What is known of `day`, if there is anything on it.
    #[must_use]
    pub fn on(&self, day: Date) -> Option<StreakDay> {
        self.days.iter().copied().find(|one| one.day == day)
    }
}
