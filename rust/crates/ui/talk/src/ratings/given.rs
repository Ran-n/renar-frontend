/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:45:57.056985
+ Revised: 	2026/12/25 13:45:57.056985
*/

//! What the page that shows the ratings knows already, so that they don't ask the server for it again.

use std::rc::Rc;

use dioxus::prelude::*;
use renar_model_api::{Episode, Watched};

/// An episode, by its season and its number in it.
type Spot = (i32, i32);

/// What the reader did with a title or an episode.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Mine {
    /// How often it was watched again; `None` for an episode not watched.
    pub again: Option<i32>,
    /// What they gave the episode. A title's rating is its entry's.
    pub rating: Option<i32>,
}

impl Mine {
    /// What `watched` says of the episode at `spot`, or of the title.
    pub(super) fn of(watched: &Watched, spot: Option<Spot>) -> Self {
        let Some(spot) = spot else {
            return Self {
                again: Some(watched.rewatch_count),
                rating: None,
            };
        };
        let mut rows = watched.watched.iter();
        let row = rows.find(|row| (row.season, row.episode) == spot);
        Self {
            again: row.map(|row| row.rewatch_count),
            rating: row.and_then(|row| row.rating),
        }
    }
}

/// The page's answers, through its context. A page that provides none has its ratings ask the server.
#[derive(Clone, Copy, PartialEq)]
pub struct Given {
    /// The episode at a place of the page's series, when it is loaded.
    pub episode: Callback<Spot, Option<Rc<Episode>>>,
    /// What the reader did with the episode at a place, or with the title; `None` while the page doesn't know.
    pub mine: Callback<Option<Spot>, Option<Mine>>,
}

#[cfg(test)]
mod tests {
    use renar_model_api::{Status, Watched, WatchedEpisode};

    use super::Mine;

    #[test]
    fn an_episode_not_watched_has_no_count_and_a_title_always_has_one() {
        let seen = WatchedEpisode {
            season: 1,
            episode: 2,
            rating: Some(80),
            rewatch_count: 3,
            ..WatchedEpisode::default()
        };
        let watched = Watched {
            overall_rating: None,
            episode_avg: None,
            combined_score: None,
            rated_episodes: 1,
            rewatch_count: 1,
            item_status: Status::Watching,
            item_episodes_watched: 1,
            item_current_season: None,
            item_current_episode: None,
            season_completed: false,
            watched: vec![seen],
            custom_stills: Vec::new(),
            season_ratings: Vec::new(),
            completed_seasons: Vec::new(),
        };
        let mine = |again, rating| Mine { again, rating };
        assert_eq!(Mine::of(&watched, Some((1, 2))), mine(Some(3), Some(80)));
        assert_eq!(Mine::of(&watched, Some((1, 3))), mine(None, None));
        assert_eq!(Mine::of(&watched, None), mine(Some(1), None));
    }
}
