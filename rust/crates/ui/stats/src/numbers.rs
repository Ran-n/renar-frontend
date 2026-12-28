/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:42.909523
+ Revised: 	2026/12/28 13:50:20.368537
*/

//! The statistics and the place in the ranking, kept above the screens: each of them shows the last ones known at once
//! and asks the server for the newest.

use dioxus::prelude::*;
use renar_model_api::{Ranking, Stats};
use renar_platform_api::{Api, ApiError};
use renar_ui_auth::ended;
use renar_ui_shared::{Account, Screen};

use crate::clock::minutes_east;
use crate::streak::StreakNow;
use crate::use_fresh;

/// Where the reader stands among everyone.
#[derive(Debug, Clone, PartialEq)]
pub enum Standing {
    /// Only premium accounts are told.
    Locked,
    /// By the metric they stand best in.
    At(Ranking),
}

/// What is known of the reader's numbers, shared through the context.
#[derive(Clone, Copy, PartialEq)]
pub struct Numbers {
    /// Whose they are.
    reader: Signal<Option<i64>>,
    pub(crate) stats: Signal<Option<Stats>>,
    pub(crate) standing: Signal<Option<Standing>>,
    pub(crate) streak: StreakNow,
    /// The last load brought nothing.
    pub(crate) failed: Signal<bool>,
    /// Counts loads: an older one that answers late is dropped.
    load: Signal<u64>,
    /// The same for the place in the ranking.
    ranks: Signal<u64>,
}

impl Numbers {
    /// Nothing known yet. Call it inside a component.
    #[must_use]
    pub fn new() -> Self {
        Self {
            reader: Signal::new(None),
            stats: Signal::new(None),
            standing: Signal::new(None),
            streak: StreakNow::new(),
            failed: Signal::new(false),
            load: Signal::new(0),
            ranks: Signal::new(0),
        }
    }

    /// Asks for the statistics. What is shown stays until they come, and also when they don't.
    pub(crate) fn refresh(mut self) {
        self.follow_account();
        let load = *self.load.peek() + 1;
        self.load.set(load);
        self.failed.set(false);
        spawn(async move {
            let answer = consume_context::<Api>().stats(minutes_east(None)).await;
            if *self.load.peek() == load {
                self.take(answer);
            }
        });
    }

    fn take(mut self, answer: Result<Stats, ApiError>) {
        match answer {
            Ok(stats) if self.stats.peek().as_ref() == Some(&stats) => {}
            Ok(stats) => self.stats.set(Some(stats)),
            Err(ApiError::SessionOver) => {}
            Err(error) if ended(&error) => {}
            Err(error) => {
                tracing::warn!(%error, "could not load the stats");
                self.failed.set(true);
            }
        }
    }

    /// Asks for the place in the ranking. A failure leaves out the row about it, or the last place known.
    pub(crate) fn rank(mut self) {
        self.follow_account();
        let rank = *self.ranks.peek() + 1;
        self.ranks.set(rank);
        spawn(async move {
            let answer = consume_context::<Api>().ranking(None).await;
            if *self.ranks.peek() != rank {
                return;
            }
            let standing = match answer {
                Ok(ranking) => Standing::At(ranking),
                Err(ApiError::Refused { status: 403, .. }) => Standing::Locked,
                Err(error) if ended(&error) => return,
                Err(error) => {
                    tracing::warn!(%error, "could not load the ranking");
                    return;
                }
            };
            if self.standing.peek().as_ref() != Some(&standing) {
                self.standing.set(Some(standing));
            }
        });
    }

    /// Another account's numbers are never shown.
    fn follow_account(mut self) {
        let reader = consume_context::<Account>().now().map(|user| user.id);
        if *self.reader.peek() != reader {
            self.reader.set(reader);
            self.stats.set(None);
            self.standing.set(None);
            self.streak.forget();
        }
    }
}

impl Default for Numbers {
    fn default() -> Self {
        Self::new()
    }
}

/// The reader's numbers, asked for again whenever `screen`, the one that calls it, is opened.
pub(crate) fn use_numbers(screen: Screen) -> Numbers {
    let numbers = use_context::<Numbers>();
    // before the first drawing: the last account's are not even seen for a moment
    use_hook(|| numbers.follow_account());
    use_fresh(screen, move || numbers.refresh());
    numbers
}

#[cfg(test)]
mod tests;
