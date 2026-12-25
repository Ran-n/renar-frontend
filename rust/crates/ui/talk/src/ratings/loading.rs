/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.440783
+ Revised: 	2026/12/25 02:50:44.440783
*/

//! Loading what something is rated. A part that doesn't come leaves its place as it was.

use dioxus::prelude::*;
use renar_model_api::{Kind, Watched};
use renar_platform_api::{Api, ApiError, EpisodeRef, Thread};

use super::store::Rated;
use crate::failure::is_over;

/// What went wrong with a part that stays as it was: only the log hears of it.
fn note_failure(error: &ApiError) {
    if !is_over(error) {
        tracing::warn!(%error, "a part of the ratings couldn't be loaded");
    }
}

impl Rated {
    /// What Renar's readers give it.
    pub(super) fn load_renar(mut self) {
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
                Some((season, number)) => api.season(id, season, lang).await.map(|episodes| {
                    let found = episodes
                        .into_iter()
                        .find(|episode| episode.episode == number);
                    let Some(found) = found else { return (None, 0) };
                    self.episode.set(Some(found.name));
                    (found.vote_average, found.vote_count)
                }),
            };
            match answer {
                Ok((average, votes)) => self.tmdb.set(average.map(|average| (average, votes))),
                Err(error) => note_failure(&error),
            }
        });
    }

    /// Reads again what the reader watched and gave.
    pub fn load_mine(mut self) {
        let Some(entry) = *self.entry.peek() else {
            self.again.set(None);
            return;
        };
        self.home.run(async move {
            match consume_context::<Api>().watched(entry).await {
                Ok(watched) => self.take_watched(&watched),
                Err(error) => note_failure(&error),
            }
        });
    }

    fn take_watched(mut self, watched: &Watched) {
        let Some((season, episode)) = self.at() else {
            self.again.set(Some(watched.rewatch_count));
            return;
        };
        let mut rows = watched.watched.iter();
        let row = rows.find(|row| (row.season, row.episode) == (season, episode));
        let (is_first, rating) = (self.again.peek().is_none(), row.and_then(|row| row.rating));
        self.again.set(row.map(|row| row.rewatch_count));
        if is_first {
            self.own.set(rating); // nothing changed: it wasn't known
        } else {
            self.take_own(rating);
        }
    }
}
