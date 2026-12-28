/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.440783
+ Revised: 	2026/12/28 09:28:27.333596
*/

//! Loading what something is rated. A part that doesn't come leaves its place as it was.

use dioxus::prelude::*;
use renar_model_api::{Episode, Kind};
use renar_platform_api::{Api, ApiError, EpisodeRef, Thread};
use renar_ui_shared::newest;

use super::given::Mine;
use super::store::Rated;
use crate::failure::is_over;

/// What went wrong with a part that stays as it was: only the log hears of it.
fn note_failure(error: &ApiError) {
    if !is_over(error) {
        tracing::warn!(%error, "a part of the ratings couldn't be loaded");
    }
}

/// The number of a load that starts now, counted in `loads`.
fn next(mut loads: CopyValue<u32>) -> u32 {
    let load = loads.cloned() + 1;
    loads.set(load);
    load
}

impl Rated {
    /// What Renar's readers give it.
    pub(super) fn load_renar(mut self) {
        let load = next(self.renar_load);
        self.home.run(async move {
            let (api, Thread { title, episode }) = (consume_context::<Api>(), self.of.cloned());
            let answer = match (episode, title.id) {
                (None, _) => api.ratings(&title).await,
                (Some((season, episode)), Some(of)) => {
                    api.episode_ratings(EpisodeRef {
                        of,
                        season,
                        episode,
                    })
                    .await
                }
                (Some(_), None) => return, // an episode of a series the catalog doesn't know has none
            };
            if self.renar_load.cloned() != load {
                return;
            }
            match answer {
                Ok(ratings) => self.renar.set(ratings),
                Err(error) => note_failure(&error),
            }
        });
    }

    /// TMDB rates films and series, not books.
    pub(super) fn load_tmdb(mut self) {
        let Thread { title, episode } = self.of.cloned();
        let Some(id) = title.id.filter(|_| title.kind != Kind::Book) else {
            return;
        };
        let lang = self.words.lang();
        self.home.run(async move {
            let api = consume_context::<Api>();
            let answer = match episode {
                None => api
                    .details(id, lang)
                    .await
                    .map(|details| (details.vote_average, details.vote_count)),
                Some(spot) => self.score_episode(id, spot).await,
            };
            match answer {
                Ok((average, votes)) => self.tmdb.set(average.map(|average| (average, votes))),
                Err(error) => note_failure(&error),
            }
        });
    }

    /// What TMDB's readers give the episode at `spot` of `title`, and how many of them: nothing when its season hasn't
    /// got it. The page's own copy of the episode will do.
    async fn score_episode(
        self,
        title: i64,
        spot: (i32, i32),
    ) -> Result<(Option<i32>, i32), ApiError> {
        if let Some(known) = self.given.and_then(|given| given.episode.call(spot)) {
            return Ok(self.take_episode(&known));
        }
        let (season, number) = spot;
        let api = consume_context::<Api>();
        let episodes = api.season(title, season, self.words.lang()).await?;
        let mut episodes = episodes.iter();
        let found = episodes.find(|episode| episode.episode == number);
        Ok(found.map_or((None, 0), |found| self.take_episode(found)))
    }

    fn take_episode(mut self, found: &Episode) -> (Option<i32>, i32) {
        self.episode.set(Some(found.name.clone()));
        (found.vote_average, found.vote_count)
    }

    /// Takes what the page knows of what the reader watched and gave, or asks for it.
    pub(super) fn first_mine(self) {
        let known = self.given.filter(|_| self.entry.peek().is_some());
        match known.and_then(|given| given.mine.call(self.at())) {
            Some(mine) => {
                next(self.mine_load);
                self.take_mine(mine);
            }
            None => self.load_mine(),
        }
    }

    /// Reads again what the reader watched and gave, and once more when something is written to it meanwhile.
    pub fn load_mine(mut self) {
        let load = next(self.mine_load);
        let Some(entry) = *self.entry.peek() else {
            self.again.set(None);
            return;
        };
        self.home.run(async move {
            let is_old = || self.mine_load.cloned() != load;
            let ask = || async move { consume_context::<Api>().watched(entry).await };
            let Some(answer) = newest(entry, is_old, ask).await else {
                return;
            };
            match answer {
                Ok(watched) => self.take_mine(Mine::of(&watched, self.at())),
                Err(error) => note_failure(&error),
            }
        });
    }

    fn take_mine(mut self, mine: Mine) {
        let is_first = self.again.peek().is_none();
        self.again.set(mine.again);
        if self.at().is_none() {
            return;
        }
        if is_first {
            self.own.set(mine.rating); // nothing changed: it wasn't known
        } else {
            self.take_own(mine.rating);
        }
    }
}

#[cfg(test)]
mod tests;
