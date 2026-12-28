/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.557386
+ Revised: 	2026/12/28 09:28:27.362165
*/

//! What a title or an episode is rated: by the reader, by Renar's readers and by TMDB's.

use dioxus::prelude::*;
use renar_model_api::{EntryChange, EpisodeSet, Ratings};
use renar_platform_api::{Api, ApiError, EpisodeRef, Part, Thread};
use renar_ui_shared::{Change, Words, use_words};
use renar_ui_watch::{change, complain};

use super::given::Given;
use super::newest::tell;
use super::scale::Scores;
use crate::home::{Home, save_entry, use_home};

/// The ratings on screen, for their parts to draw and act on.
#[derive(Clone, Copy, PartialEq)]
pub struct Rated {
    pub(super) of: CopyValue<Thread>,
    /// The reader's library entry, when there is one.
    pub entry: Signal<Option<i64>>,
    /// The reader's own rating.
    pub own: Signal<Option<i32>>,
    /// How often it was watched again; `None` for an episode not watched, or while that isn't known.
    pub again: Signal<Option<i32>>,
    /// The episode's name.
    pub episode: Signal<Option<String>>,
    pub(super) renar: Signal<Ratings>,
    pub(super) tmdb: Signal<Option<(i32, i32)>>,
    /// What the page knows, when it says so.
    pub(super) given: Option<Given>,
    /// Counts the times the reader's own part was asked for or given: an older answer is dropped.
    pub(super) mine_load: CopyValue<u32>,
    /// The same for what Renar's readers give.
    pub(super) renar_load: CopyValue<u32>,
    pub(super) home: Home,
    pub(super) words: Words,
}

/// The ratings of `of`, already loading. `own` is the reader's rating as far as it is known.
pub fn use_rated(of: &Thread, own: Option<i32>) -> Rated {
    let rated = Rated {
        of: use_hook(|| CopyValue::new(of.clone())),
        entry: use_signal(|| None),
        own: use_signal(|| own),
        again: use_signal(|| None),
        episode: use_signal(|| None),
        renar: use_signal(Ratings::default),
        tmdb: use_signal(|| None),
        given: try_use_context::<Given>(),
        mine_load: use_hook(|| CopyValue::new(0)),
        renar_load: use_hook(|| CopyValue::new(0)),
        home: use_home(),
        words: use_words(),
    };
    use_hook(|| {
        rated.load_renar();
        rated.load_tmdb();
    });
    rated
}

impl Rated {
    /// The outside scores.
    pub fn scores(self) -> Scores {
        Scores::new(&self.renar.read(), *self.tmdb.read())
    }

    pub(super) fn at(self) -> Option<(i32, i32)> {
        self.of.read().episode
    }

    /// Which part of the entry it is.
    pub fn part(self) -> Part {
        self.at().map_or(Part::Whole, |(season, episode)| {
            Part::Episode(season, episode)
        })
    }

    /// The reader's entry is `entry` now, and `own` their rating of the title.
    pub fn take_entry(mut self, entry: Option<i64>, own: Option<i32>) {
        let before = *self.entry.peek();
        if self.at().is_none() {
            match before {
                None => self.show_own(own), // nothing changed: it wasn't known, and Renar's average has it already
                Some(_) => self.take_own(own),
            }
        }
        if before != entry {
            self.entry.set(entry);
            self.first_mine();
        }
    }

    /// The reader's rating is `rating` now, which moved Renar's average.
    pub fn take_own(self, rating: Option<i32>) {
        if *self.own.peek() != rating {
            self.show_own(rating);
            self.load_renar();
        }
    }

    /// Shows `rating` as the reader's, also on their comments.
    fn show_own(mut self, rating: Option<i32>) {
        if *self.own.peek() != rating {
            self.own.set(rating);
            tell(&self.of.read(), rating);
        }
    }

    /// Something changed on this device or another.
    pub fn hear(self, change: &Change) {
        match change {
            Change::Entry(entry) if Some(entry.id) == *self.entry.peek() => {
                if self.at().is_none() {
                    self.take_own(entry.rating);
                }
                self.load_mine();
            }
            Change::Everything => {
                self.load_renar();
                self.load_mine();
            }
            Change::Entry(_) | Change::Removed(_) => {}
        }
    }

    /// Gives it `rating`, or takes the reader's away. An episode rated is an episode watched.
    pub fn rate(self, rating: Option<i32>) {
        let Some(entry) = *self.entry.peek() else {
            return;
        };
        let at = self.at();
        self.home.run(async move {
            let saved = match at {
                None => {
                    let rating = Some(rating);
                    let change = EntryChange {
                        rating,
                        ..EntryChange::default()
                    };
                    save_entry(entry, change).await.map(drop)
                }
                Some((season, episode)) => {
                    let of = EpisodeRef {
                        of: entry,
                        season,
                        episode,
                    };
                    rate_episode(of, rating).await
                }
            };
            match saved {
                Ok(()) => self.take_own(rating),
                Err(error) => complain(&error, None),
            }
        });
    }
}

/// Writes the reader's `rating` of the episode `of`, which marks it as watched too.
async fn rate_episode(of: EpisodeRef, rating: Option<i32>) -> Result<(), ApiError> {
    let write = EpisodeSet {
        watched: Some(true),
        rating,
        ..EpisodeSet::default()
    };
    let set = move |api: Api| async move { api.set_episode(of, &write).await.map(drop) };
    change(of.of, set).await
}
