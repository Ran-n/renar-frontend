/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.507616
+ Revised: 	2026/12/29 16:29:20.508109
*/

//! What the reader has watched of a title, and what they gave its episodes and seasons.

use std::collections::{BTreeMap, BTreeSet};

use renar_model_api::{
    Episode, EpisodeCustomStill, RatingsSummary, UndoRewatch, Watched, WatchedEpisode,
};
use renar_model_i18n::fill;
use renar_ui_shared::Words;
use renar_ui_watch::is_to_come;

/// An episode's season and number.
pub type Spot = (i32, i32);
/// Some episodes of one season.
pub type Lot = (i32, Vec<i32>);
/// Episodes by their season.
pub type Lots = Vec<Lot>;

/// Whether episodes are being marked as watched or the other way round.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Mark {
    Watched,
    Unwatched,
}

/// The numbers a write answers with.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct Summary {
    pub episode_average: Option<i32>,
    pub combined: Option<i32>,
    pub rated: i32,
    pub rewatches: i32,
}

impl From<&RatingsSummary> for Summary {
    fn from(summary: &RatingsSummary) -> Self {
        Self {
            episode_average: summary.episode_avg,
            combined: summary.combined_score,
            rated: summary.rated_episodes,
            rewatches: summary.rewatch_count,
        }
    }
}

/// "Episodes 82/100 (5 rated) · Combined: 85"; `None` while nothing has a grade.
pub fn summary_line(summary: Summary, words: Words) -> Option<String> {
    let given = |score: Option<i32>| {
        score
            .filter(|&score| score > 0)
            .map(|score| score.to_string())
    };
    let rated = summary.rated.to_string();
    let episodes = given(summary.episode_average).map(|average| {
        fill(
            words.tr("Episodes {avg}/100 ({n} rated)"),
            &[("avg", &average), ("n", &rated)],
        )
    });
    let combined = given(summary.combined)
        .map(|score| fill(words.tr("Combined: {score}"), &[("score", &score)]));
    let parts: Vec<_> = [episodes, combined].into_iter().flatten().collect();
    (!parts.is_empty()).then(|| parts.join(" · "))
}

/// The part of an undone rewatch that every other write answers too.
pub fn summary_of(undone: &UndoRewatch) -> RatingsSummary {
    RatingsSummary {
        overall_rating: undone.overall_rating,
        episode_avg: undone.episode_avg,
        combined_score: undone.combined_score,
        rated_episodes: undone.rated_episodes,
        rewatch_count: undone.rewatch_count,
        item_status: undone.item_status,
        item_episodes_watched: undone.item_episodes_watched,
        item_current_season: undone.item_current_season,
        item_current_episode: undone.item_current_episode,
        season_completed: undone.season_completed,
    }
}

/// Everything the reader did with a title, as the server last said and as the writes since have left it.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct History {
    pub watched: BTreeMap<Spot, WatchedEpisode>,
    /// The reader's own pictures of episodes.
    pub stills: Vec<EpisodeCustomStill>,
    /// What the reader gave each season.
    pub grades: BTreeMap<i32, i32>,
    /// The seasons whose every aired episode is watched, which may be rated.
    pub completed: BTreeSet<i32>,
    pub summary: Summary,
}

impl From<Watched> for History {
    fn from(watched: Watched) -> Self {
        let summary = Summary {
            episode_average: watched.episode_avg,
            combined: watched.combined_score,
            rated: watched.rated_episodes,
            rewatches: watched.rewatch_count,
        };
        let episodes = watched.watched.into_iter();
        let grades = watched.season_ratings.into_iter();
        Self {
            watched: episodes
                .map(|seen| ((seen.season, seen.episode), seen))
                .collect(),
            stills: watched.custom_stills,
            grades: grades.map(|grade| (grade.season, grade.rating)).collect(),
            completed: watched.completed_seasons.into_iter().collect(),
            summary,
        }
    }
}

impl History {
    /// Takes over that the episodes of `lots` were marked.
    pub fn mark(&mut self, lots: &[Lot], mark: Mark) {
        let spots = lots
            .iter()
            .flat_map(|(season, episodes)| episodes.iter().map(|episode| (*season, *episode)));
        for spot @ (season, episode) in spots {
            match mark {
                Mark::Watched => {
                    let new = WatchedEpisode {
                        season,
                        episode,
                        watched_at: Some(jiff::Timestamp::now()),
                        ..WatchedEpisode::default()
                    };
                    self.watched.entry(spot).or_insert(new);
                }
                Mark::Unwatched => {
                    self.watched.remove(&spot);
                }
            }
        }
    }

    /// How many episodes of `season` are watched.
    pub fn watched_in(&self, season: i32) -> usize {
        self.watched
            .range((season, i32::MIN)..=(season, i32::MAX))
            .count()
    }

    /// The watched episodes after `spot`, in its season or a later one.
    pub fn after(&self, (season, episode): Spot) -> Lots {
        let mut lots = Lots::new();
        for &(later, number) in self
            .watched
            .range((season, episode + 1)..)
            .map(|(spot, _)| spot)
        {
            match lots.last_mut() {
                Some((last, numbers)) if *last == later => numbers.push(number),
                _ => lots.push((later, vec![number])),
            }
        }
        lots
    }

    /// Those of a season's `episodes` that are out, come before `before` when it is given, and aren't watched.
    pub fn missing<'a>(
        &self,
        episodes: impl IntoIterator<Item = &'a Episode>,
        before: Option<i32>,
    ) -> Vec<i32> {
        let open = episodes.into_iter().filter(|episode| {
            before.is_none_or(|before| episode.episode < before)
                && !self
                    .watched
                    .contains_key(&(episode.season, episode.episode))
                && !is_to_come(episode)
        });
        open.map(|episode| episode.episode).collect()
    }

    /// Whether every one of a season's `episodes` that can be marked is; `None` when none can, as before the first is out.
    pub fn is_all_marked<'a>(
        &self,
        season: i32,
        episodes: impl IntoIterator<Item = &'a Episode>,
    ) -> Option<bool> {
        let markable = markable(episodes, Mark::Watched);
        let mut open = markable
            .iter()
            .filter(|episode| !self.watched.contains_key(&(season, **episode)));
        (!markable.is_empty()).then(|| open.next().is_none())
    }

    /// The reader's own picture of an episode.
    pub fn still(&self, (season, episode): Spot) -> Option<&EpisodeCustomStill> {
        let mut stills = self.stills.iter();
        stills.find(|still| (still.season, still.episode) == (season, episode))
    }
}

/// The numbers a mark is sent for: an episode still to come can't be watched, and one that was marked can always go back.
pub fn markable<'a>(episodes: impl IntoIterator<Item = &'a Episode>, mark: Mark) -> Vec<i32> {
    let episodes = episodes.into_iter();
    let allowed = episodes.filter(|episode| mark == Mark::Unwatched || !is_to_come(episode));
    allowed.map(|episode| episode.episode).collect()
}

/// How many episodes `lots` holds.
pub fn count(lots: &[Lot]) -> usize {
    lots.iter().map(|(_, episodes)| episodes.len()).sum()
}

#[cfg(test)]
mod tests {
    use renar_model_api::Episode;

    use super::{History, Mark, count, markable};

    fn episode(season: i32, number: i32, day: Option<&str>) -> Episode {
        Episode {
            season,
            episode: number,
            air_date: day.map(str::to_owned),
            ..Episode::default()
        }
    }

    fn seen(lots: &[(i32, &[i32])]) -> History {
        let lots: Vec<_> = lots
            .iter()
            .map(|(season, episodes)| (*season, episodes.to_vec()))
            .collect();
        let mut history = History::default();
        history.mark(&lots, Mark::Watched);
        history
    }

    #[test]
    fn what_comes_after_an_episode_reaches_into_later_seasons() {
        let history = seen(&[(1, &[1, 2, 3]), (2, &[1]), (3, &[4, 5])]);
        let after = history.after((1, 2));
        assert_eq!(after, [(1, vec![3]), (2, vec![1]), (3, vec![4, 5])]);
        assert_eq!(count(&after), 4);
        assert!(history.after((3, 5)).is_empty());
    }

    #[test]
    fn a_gap_leaves_out_what_is_watched_or_still_to_come() {
        let history = seen(&[(1, &[2])]);
        let season = [
            episode(1, 1, Some("2001-01-01")),
            episode(1, 2, Some("2001-01-08")),
            episode(1, 3, None),
            episode(1, 4, Some("9000-01-01")),
        ];
        assert_eq!(history.missing(&season, None), [1, 3]);
        assert_eq!(history.missing(&season, Some(3)), [1]);
    }

    #[test]
    fn an_episode_to_come_can_only_be_unmarked() {
        let season = [episode(1, 1, None), episode(1, 2, Some("9000-01-01"))];
        assert_eq!(markable(&season, Mark::Watched), [1]);
        assert_eq!(markable(&season, Mark::Unwatched), [1, 2]);
    }

    #[test]
    fn a_leaked_episode_is_marked_like_one_that_aired() {
        let leaked = Episode {
            leaked_at: Some(jiff::Timestamp::UNIX_EPOCH),
            ..episode(1, 2, Some("9000-01-01"))
        };
        let season = [
            episode(1, 1, Some("2001-01-01")),
            leaked,
            episode(1, 3, Some("9000-01-08")),
        ];
        assert_eq!(markable(&season, Mark::Watched), [1, 2]);
        let history = seen(&[(1, &[1])]);
        assert_eq!(history.missing(&season, None), [2]);
        assert_eq!(history.is_all_marked(1, &season), Some(false));
        assert_eq!(seen(&[(1, &[1, 2])]).is_all_marked(1, &season), Some(true));
    }

    #[test]
    fn marking_again_keeps_what_is_known_of_a_watch() {
        let mut history = seen(&[(1, &[1])]);
        history
            .watched
            .entry((1, 1))
            .and_modify(|seen| seen.rating = Some(80));
        history.mark(&[(1, vec![1, 2])], Mark::Watched);
        assert_eq!(history.watched[&(1, 1)].rating, Some(80));
        history.mark(&[(1, vec![1])], Mark::Unwatched);
        assert_eq!(history.watched.len(), 1);
    }
}
