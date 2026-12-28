/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.622323
+ Revised: 	2026/12/28 12:19:21.713010
*/

//! Marking episodes as watched, and everything that hangs on it: rewatches, grades, and catching up with what was skipped.

use std::rc::Rc;

use dioxus::prelude::*;
use renar_model_api::{Episode, EpisodeBulk, EpisodeSet, RatingsSummary, WatchedEpisode};
use renar_model_i18n::fill;
use renar_platform_api::{Api, ApiError, EpisodeRef, Part};
use renar_ui_watch::is_future;

use crate::asks::Ask;
use crate::history::{Lots, Mark, Spot, count, markable, summary_of};
use crate::page::{Page, words};
use crate::seasons::before;

/// Seasons asked for to look for skipped episodes, at most. The server lets a computer ask 600 things a minute, and marking
/// what is found takes as many writes again. A series with more to look through has "Mark show watched".
const MOST_ASKED: usize = 60;
/// Seasons named in a message, which has little room.
const MOST_NAMED: usize = 8;

/// Where `episode` is in its series.
pub fn spot(episode: &Episode) -> Spot {
    (episode.season, episode.episode)
}

/// What a write to several seasons did.
struct Marked {
    done: Lots,
    failed: Vec<i32>,
}

/// Marks `lots`, a season at a time. One that fails doesn't stop the rest; a session that ended does.
async fn mark_each(api: Api, entry: i64, (lots, mark): (Lots, Mark)) -> Result<Marked, ApiError> {
    let mut marked = Marked {
        done: Vec::new(),
        failed: Vec::new(),
    };
    for (season, episodes) in lots {
        let write = EpisodeBulk {
            season,
            episodes,
            watched: Some(mark == Mark::Watched),
            ..EpisodeBulk::default()
        };
        match api.set_episodes(entry, &write).await {
            Ok(_) => marked.done.push((season, write.episodes)),
            Err(error) if error.is_signed_out() => return Err(error),
            Err(error) => {
                tracing::warn!(%error, season, "a season couldn't be marked");
                marked.failed.push(season);
            }
        }
    }
    Ok(marked)
}

fn listed(mut seasons: Vec<i32>) -> String {
    seasons.sort_unstable();
    let named = seasons.iter().take(MOST_NAMED);
    let mut named: Vec<_> = named.map(ToString::to_string).collect();
    if seasons.len() > MOST_NAMED {
        named.push("…".to_owned());
    }
    named.join(", ")
}

impl Page {
    /// What is known of the reader's watch of an episode.
    pub fn watch_of(self, spot: Spot) -> Option<WatchedEpisode> {
        self.history
            .peek()
            .came()
            .and_then(|history| history.watched.get(&spot).cloned())
    }

    /// The check of an episode: marks it, takes its last rewatch back, or unmarks it.
    pub async fn check(self, episode: Rc<Episode>) {
        match self.watch_of(spot(&episode)) {
            Some(watch) if watch.rewatch_count > 0 => self.undo(watch).await,
            Some(_) => self.unmark(&episode).await,
            None if is_future(episode.air_date.as_deref()) => {}
            None => self.mark(&episode).await,
        }
    }

    async fn set(self, episode: &Episode, write: EpisodeSet) -> Option<RatingsSummary> {
        let (season, episode) = spot(episode);
        let write = move |api: Api, of| async move {
            api.set_episode(
                EpisodeRef {
                    of,
                    season,
                    episode,
                },
                &write,
            )
            .await
        };
        self.send(write).await
    }

    async fn mark(self, episode: &Episode) {
        let write = EpisodeSet {
            watched: Some(true),
            ..EpisodeSet::default()
        };
        let Some(summary) = self.set(episode, write).await else {
            return;
        };
        let here = spot(episode);
        self.edit(|history| history.mark(&[(here.0, vec![here.1])], Mark::Watched));
        self.note_season(&summary, here.0);
        self.take(&summary);
        self.offer_earlier(here).await;
    }

    async fn unmark(self, episode: &Episode) {
        let write = EpisodeSet {
            watched: Some(false),
            ..EpisodeSet::default()
        };
        let Some(summary) = self.set(episode, write).await else {
            return;
        };
        let here = spot(episode);
        // an episode without a day, or still to come, never counted for its season
        let counted = episode
            .air_date
            .as_deref()
            .is_some_and(|day| !day.is_empty() && !is_future(Some(day)));
        self.edit(|history| {
            history.mark(&[(here.0, vec![here.1])], Mark::Unwatched);
            if counted {
                history.completed.remove(&here.0);
            }
        });
        self.take(&summary);
        self.offer_later(here);
    }

    async fn undo(self, watch: WatchedEpisode) {
        let here = (watch.season, watch.episode);
        let part = Part::Episode(here.0, here.1);
        let done = self
            .send(move |api: Api, of| async move { api.undo_rewatch(of, part).await })
            .await;
        let Some(undone) = done else { return };
        let was_rated = undone.rating_cleared;
        self.edit(|history| {
            let before = WatchedEpisode {
                rewatch_count: watch.rewatch_count - 1,
                rating: None,
                ..watch
            };
            history.watched.insert(here, before);
        });
        self.take(&summary_of(&undone));
        if was_rated {
            self.say(words().tr("Rating removed"));
        }
    }

    /// Counts one more watch of an episode.
    pub async fn watch_again(self, (season, episode): Spot) {
        let part = Part::Episode(season, episode);
        let done = self
            .send(move |api: Api, of| async move { api.rewatch(of, part).await })
            .await;
        let Some(summary) = done else { return };
        self.edit(|history| {
            if let Some(watch) = history.watched.get_mut(&(season, episode)) {
                watch.rewatch_count += 1;
            }
        });
        self.take(&summary);
    }

    /// Grades an episode, or takes its grade off.
    pub async fn rate_episode(self, episode: Rc<Episode>, rating: Option<i32>) {
        let write = EpisodeSet {
            watched: Some(true),
            rating,
            ..EpisodeSet::default()
        };
        let Some(summary) = self.set(&episode, write).await else {
            return;
        };
        self.edit(|history| {
            if let Some(watch) = history.watched.get_mut(&spot(&episode)) {
                watch.rating = rating;
            }
        });
        self.take(&summary);
    }

    /// Grades a season, or takes its grade off.
    pub async fn rate_season(self, season: i32, rating: Option<i32>) {
        let write = move |api: Api, of| async move {
            match rating {
                Some(rating) => api.rate_season(of, season, rating).await.map(drop),
                None => api.unrate_season(of, season).await,
            }
        };
        if self.send(write).await.is_none() {
            return;
        }
        self.edit(|history| {
            history.grades.remove(&season);
            history.grades.extend(rating.map(|rating| (season, rating)));
        });
    }

    /// Marks the season that is shown, whole, or unmarks it.
    pub async fn mark_season(self, mark: Mark) {
        let Some(season) = *self.season.peek() else {
            return;
        };
        let Some(episodes) = self.episodes_of(season) else {
            return;
        };
        let numbers = markable(episodes.iter().map(Rc::as_ref), mark);
        if numbers.is_empty() {
            return;
        }
        let write = EpisodeBulk {
            season,
            episodes: numbers.clone(),
            watched: Some(mark == Mark::Watched),
            ..EpisodeBulk::default()
        };
        let done = self
            .send(move |api: Api, of| async move { api.set_episodes(of, &write).await })
            .await;
        let Some(summary) = done else { return };
        self.edit(|history| {
            history.mark(&[(season, numbers)], mark);
            if mark == Mark::Unwatched {
                history.completed.remove(&season);
            }
        });
        self.note_season(&summary, season);
        self.take(&summary);
    }

    /// Marks every season, or unmarks them. The ones not opened yet are loaded for it.
    pub async fn mark_show(self, mark: Mark) {
        let seasons = {
            let details = self.details.peek();
            let seasons = details.came().and_then(|details| details.seasons.as_ref());
            seasons
                .into_iter()
                .flatten()
                .map(|season| season.season)
                .collect::<Vec<_>>()
        };
        let (mut lots, mut failed) = (Lots::new(), Vec::new());
        for (season, episodes) in self.all_of(seasons).await {
            match episodes {
                Some(episodes) => {
                    lots.push((season, markable(episodes.iter().map(Rc::as_ref), mark)));
                }
                None => failed.push(season),
            }
        }
        lots.retain(|(_, episodes)| !episodes.is_empty());
        let Some(marked) = self.mark_lots(lots, mark).await else {
            return;
        };
        failed.extend(marked);
        if !failed.is_empty() {
            let text = words().tr(match mark {
                Mark::Watched => "Could not mark season(s) {seasons}. Please try again",
                Mark::Unwatched => "Could not unmark season(s) {seasons}. Please try again",
            });
            self.warn(fill(text, &[("seasons", &listed(failed))]));
        }
    }

    /// Marks episodes of several seasons. Answers the seasons that failed; `None` when nothing could be sent.
    async fn mark_lots(self, lots: Lots, mark: Mark) -> Option<Vec<i32>> {
        let done = self
            .send(move |api: Api, of| mark_each(api, of, (lots, mark)))
            .await?;
        self.edit(|history| {
            history.mark(&done.done, mark);
            if mark == Mark::Unwatched {
                history
                    .completed
                    .retain(|season| done.done.iter().all(|(other, _)| other != season));
            }
        });
        Some(done.failed)
    }

    /// Marks what the reader skipped before an episode.
    pub async fn catch_up(self, lots: Lots) {
        let failed = self.mark_lots(lots, Mark::Watched).await;
        if failed.is_some_and(|failed| !failed.is_empty()) {
            self.warn(words().tr("Could not mark all earlier episodes. Please try again"));
        }
    }

    /// Unmarks what the reader had watched after an episode.
    pub async fn take_back(self, lots: Lots) {
        let failed = self.mark_lots(lots, Mark::Unwatched).await;
        if failed.is_some_and(|failed| !failed.is_empty()) {
            self.warn(words().tr("Could not unmark all later episodes. Please try again"));
        }
    }

    /// Whether a question about `spot` is still in place: the page is open, and on it if it shows one episode.
    fn is_about(self, spot: Spot) -> bool {
        self.here.is_open() && self.only.peek().is_none_or(|only| only == spot)
    }

    /// The seasons before `season` that may have an episode the reader skipped. `None` when the catalog can't be asked
    /// which there are, or there are too many to look through.
    async fn earlier_seasons(self, season: i32) -> Option<Vec<i32>> {
        if season <= 1 {
            return Some(Vec::new());
        }
        let mut earlier = before(&self.known_seasons().await?, season);
        if let Some(history) = self.history.peek().came() {
            earlier.retain(|season| !history.completed.contains(season));
        }
        let is_here = |season: &&i32| self.episodes_of(**season).is_some();
        let asked = earlier.len() - earlier.iter().filter(is_here).count();
        (asked <= MOST_ASKED).then_some(earlier)
    }

    /// Offers to mark the episodes before `here` that aren't watched, in its season and the earlier ones.
    async fn offer_earlier(self, here: Spot) {
        let mut lots = Lots::new();
        let mut unreadable = Vec::new();
        let Some(earlier) = self.earlier_seasons(here.0).await else {
            return; // a count without those seasons would be wrong
        };
        let earlier = self.all_of(earlier).await;
        if !self.is_about(here) {
            return;
        }
        let own = (here.0, self.episodes_of(here.0));
        for (season, episodes) in earlier.into_iter().chain([own]) {
            let Some(episodes) = episodes else {
                unreadable.push(season);
                continue;
            };
            let until = (season == here.0).then_some(here.1);
            let history = self.history.peek();
            let missing = history
                .came()
                .map(|history| history.missing(episodes.iter().map(Rc::as_ref), until));
            lots.extend(
                missing
                    .filter(|missing| !missing.is_empty())
                    .map(|missing| (season, missing)),
            );
        }
        if !unreadable.is_empty() {
            // a season left out would make the count offered wrong
            let text = words()
                .tr("Could not load seasons {seasons} to check earlier episodes. Try again.");
            self.warn(fill(text, &[("seasons", &listed(unreadable))]));
        } else if count(&lots) > 0 {
            self.offer(Ask::Earlier(lots));
        }
    }

    /// Offers to unmark the watched episodes after `here`.
    fn offer_later(self, here: Spot) {
        let later = self
            .history
            .peek()
            .came()
            .map(|history| history.after(here))
            .unwrap_or_default();
        if !later.is_empty() && self.is_about(here) {
            self.offer(Ask::Later(later));
        }
    }

    /// Keeps the seasons that may be rated current: the server says when a write finished one.
    fn note_season(self, summary: &RatingsSummary, season: i32) {
        if !summary.season_completed {
            return;
        }
        let graded = self
            .history
            .peek()
            .came()
            .is_some_and(|history| history.grades.contains_key(&season));
        self.edit(|history| {
            history.completed.insert(season);
        });
        if !graded && self.only.peek().is_none() {
            self.say(words().tr("Season finished. You can rate it now"));
        }
    }
}

#[cfg(test)]
mod tests {
    use super::listed;

    #[test]
    fn seasons_are_named_in_order() {
        assert_eq!(listed(vec![10, 2, 1]), "1, 2, 10");
        let many = listed((1..=90).collect());
        assert_eq!(many, "1, 2, 3, 4, 5, 6, 7, 8, …");
    }
}
