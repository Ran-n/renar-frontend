/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:12.849479
+ Revised: 	2026/12/24 09:41:12.849479
*/

//! A title's own page: what it is, its seasons, and what the reader has watched of it.

use serde::Deserialize;

use crate::Person;

/// A season as the title's details list it.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct Season {
    /// The season's number.
    pub season: u32,
    /// How many episodes it has.
    #[serde(default)]
    pub episode_count: u32,
}

/// `GET /catalog/{id}`.
#[derive(Debug, Clone, PartialEq, Default, Deserialize)]
pub struct Details {
    /// The plot.
    pub overview: Option<String>,
    /// Genre names.
    #[serde(default)]
    pub genres: Vec<String>,
    /// Minutes, per episode for a series.
    pub runtime_minutes: Option<u32>,
    /// Seasons in all.
    pub total_seasons: Option<u32>,
    /// Episodes in all.
    pub total_episodes: Option<u32>,
    /// "Ended", "Returning Series"...
    pub show_status: Option<String>,
    /// The catalog's score, 0 to 100.
    pub vote_average: Option<f64>,
    /// How many votes are behind it.
    #[serde(default)]
    pub vote_count: u32,
    /// The seasons; None for a film.
    pub seasons: Option<Vec<Season>>,
}

impl Details {
    /// The facts line: seasons, episodes, whether it goes on.
    #[must_use]
    pub fn facts(&self) -> Vec<String> {
        let counted = |n: Option<u32>, one: &str, many: &str| {
            n.map(|n| format!("{n} {}", if n == 1 { one } else { many }))
        };
        [
            counted(self.total_seasons, "season", "seasons"),
            counted(self.total_episodes, "episode", "episodes"),
            self.show_status.clone(),
        ]
        .into_iter()
        .flatten()
        .collect()
    }
}

/// `GET /catalog/{id}/credits`.
#[derive(Debug, Clone, PartialEq, Eq, Default, Deserialize)]
pub struct Credits {
    /// The cast, first billed first.
    #[serde(default)]
    pub cast: Vec<Person>,
    /// The director, or a series' creators.
    #[serde(default)]
    pub directors: Vec<Person>,
}

/// `GET /media/ratings`: what Renar's readers give it.
#[derive(Debug, Clone, PartialEq, Default, Deserialize)]
pub struct Ratings {
    /// The average, 0 to 100.
    pub average: Option<f64>,
    /// How many ratings.
    #[serde(default)]
    pub count: u32,
}

/// One episode of a season's list.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct Episode {
    /// Season number.
    pub season: u32,
    /// Episode number.
    pub episode: u32,
    /// Its name.
    pub name: String,
    /// When it aired (YYYY-MM-DD).
    pub air_date: Option<String>,
}

/// One episode the reader has watched.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct WatchedEpisode {
    /// Season number.
    pub season: u32,
    /// Episode number.
    pub episode: u32,
}

/// `GET /media/{id}/episodes`.
#[derive(Debug, Clone, PartialEq, Eq, Default, Deserialize)]
pub struct Watched {
    /// The episodes watched.
    #[serde(default)]
    pub watched: Vec<WatchedEpisode>,
}

impl Watched {
    /// Whether the reader has watched `episode`.
    #[must_use]
    pub fn has(&self, episode: &Episode) -> bool {
        self.watched
            .iter()
            .any(|w| w.season == episode.season && w.episode == episode.episode)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn facts_count_in_words_and_skip_what_is_unknown() {
        let one = Details {
            total_seasons: Some(1),
            total_episodes: Some(6),
            ..Details::default()
        };
        assert_eq!(one.facts(), ["1 season", "6 episodes"]);
        assert!(Details::default().facts().is_empty());
    }

    #[test]
    fn an_episode_is_watched_by_season_and_number() {
        let seen = Watched {
            watched: vec![WatchedEpisode {
                season: 1,
                episode: 2,
            }],
        };
        let at = |season, episode| Episode {
            season,
            episode,
            name: String::new(),
            air_date: None,
        };
        assert!(seen.has(&at(1, 2)));
        assert!(!seen.has(&at(2, 2)));
    }
}
