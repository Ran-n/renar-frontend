/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 05:31:36.367024
+ Revised: 	2026/12/27 15:55:40.076337
*/

//! Whose grades the grid of a series can show, all in one list, and the mean of them.
//!
//! A new source is one entry of [`SOURCES`]: one that comes with the catalog's episodes says where in them
//! ([`From::Episodes`]), one of the server's own how to ask for it ([`From::Server`]). With `votes`, the metagrades count it.

use std::collections::BTreeMap;
use std::pin::Pin;

use dioxus::prelude::*;
use renar_model_api::Episode;
use renar_platform_api::Api;

use crate::history::{History, Spot};
use crate::page::{Answer, EpisodeList};

/// The grades of a series' episodes; one without a grade isn't there.
pub type Grades = BTreeMap<Spot, i32>;

/// The answer of a source that is on its way; `None` when the session ended meanwhile.
pub type Asking = Pin<Box<dyn Future<Output = Option<Answer<Grades>>>>>;

/// Where a source's grades come from.
#[derive(Debug, Clone, Copy)]
pub enum From {
    /// What the reader gave: only for a series of their library.
    Own,
    /// In each of the catalog's episodes.
    Episodes(fn(&Episode) -> Option<i32>),
    /// One request for the whole series.
    Server(fn(i64) -> Asking),
    /// The mean of every source with a vote.
    Mean,
}

/// Somebody whose grades the grid knows.
#[derive(Debug, Clone, Copy)]
pub struct Source {
    /// What it is kept under when the reader picks it. Never changes.
    pub key: &'static str,
    /// Its short name, a text to translate unless it is a name.
    pub name: &'static str,
    /// What the shared picture calls it, a text to translate.
    pub label: &'static str,
    /// Whether the reader can pick it. One that can't still votes.
    pub shows: bool,
    /// Whether the metagrades count it, as one vote whoever is behind it.
    pub votes: bool,
    pub from: From,
}

impl Source {
    const fn is_own(&self) -> bool {
        matches!(self.from, From::Own)
    }
}

/// Every source, in the order the reader sees them.
pub static SOURCES: [Source; 4] = [
    Source {
        key: "own",
        name: "Mine",
        label: "My grades",
        shows: true,
        votes: false,
        from: From::Own,
    },
    Source {
        key: RENAR,
        name: "Renar's",
        label: "Renar average",
        shows: true,
        votes: true,
        from: From::Server(ask_renar),
    },
    Source {
        key: META,
        name: "Metagrades",
        label: "Metagrades",
        shows: true,
        votes: false,
        from: From::Mean,
    },
    Source {
        key: "tmdb",
        name: "TMDB",
        label: "TMDB average",
        shows: false,
        votes: true,
        // the catalog sends 0 for "nobody voted"
        from: From::Episodes(|episode| episode.vote_average.filter(|&grade| grade != 0)),
    },
];

/// The key of the one every reader starts with.
const RENAR: &str = "renar";

/// The key of the mean of them all.
pub const META: &str = "overall";

fn ask_renar(title: i64) -> Asking {
    Box::pin(async move {
        let ratings = consume_context::<Api>().all_episode_ratings(title).await;
        let graded = ratings.map(|ratings| {
            let graded = ratings.into_iter();
            graded
                .map(|rating| ((rating.season, rating.episode), rating.average))
                .collect()
        });
        Answer::read(graded, "a series' ratings")
    })
}

/// The sources a reader can pick: their own grades are only there with an `entry` of theirs for the series.
pub fn offered(entry: Option<i64>) -> impl Iterator<Item = &'static Source> {
    let sources = SOURCES.iter();
    sources.filter(move |source| source.shows && (entry.is_some() || !source.is_own()))
}

/// The source kept under `key`, or Renar's when there is none or it isn't offered with `entry`.
pub fn picked(key: &str, entry: Option<i64>) -> &'static Source {
    let find = |key: &str| offered(entry).find(|source| source.key == key);
    find(key).or_else(|| find(RENAR)).unwrap_or(&SOURCES[0])
}

/// What is known so far of a series, to take every source's grades from.
#[derive(Clone, Copy)]
pub struct Known<'a> {
    pub seasons: &'a BTreeMap<i32, Answer<EpisodeList>>,
    pub history: &'a Answer<History>,
    /// What each source that has a request of its own answered, by its key.
    pub asked: &'a BTreeMap<&'static str, Answer<Grades>>,
}

impl Known<'_> {
    /// The grades of `source`, one of `sources`. Those that come with the episodes grow with each season.
    pub fn grades(&self, source: &Source, sources: &[Source]) -> Answer<Grades> {
        match source.from {
            From::Own => match self.history {
                Answer::Came(history) => Answer::Came(own(history)),
                Answer::Waiting => Answer::Waiting,
                Answer::Nothing | Answer::Failed => Answer::Failed,
            },
            From::Episodes(grade) => {
                let episodes = self.seasons.values().filter_map(Answer::came);
                let episodes = episodes.flat_map(|episodes| episodes.iter());
                let graded = episodes.filter_map(|episode| {
                    Some(((episode.season, episode.episode), grade(episode)?))
                });
                Answer::Came(graded.collect())
            }
            From::Server(_) => {
                let answer = self.asked.get(source.key);
                answer.cloned().unwrap_or(Answer::Waiting)
            }
            From::Mean => self.mean(sources),
        }
    }

    /// The mean of the sources with a vote, episode by episode. While one is missing there is none: a mean without it
    /// would pass for the whole.
    fn mean(&self, sources: &[Source]) -> Answer<Grades> {
        let mut votes: BTreeMap<Spot, Vec<i32>> = BTreeMap::new();
        for source in sources.iter().filter(|source| source.votes) {
            let grades = match self.grades(source, &[]) {
                Answer::Came(grades) => grades,
                missing => return missing,
            };
            for (spot, grade) in grades {
                votes.entry(spot).or_default().push(grade);
            }
        }
        let means = votes.into_iter();
        Answer::Came(means.map(|(spot, votes)| (spot, mean(&votes))).collect())
    }
}

fn own(history: &History) -> Grades {
    let watched = history.watched.iter();
    watched
        .filter_map(|(spot, seen)| Some((*spot, seen.rating?)))
        .collect()
}

/// The mean of `votes`, to the nearest whole grade and a half up. There is at least one.
fn mean(votes: &[i32]) -> i32 {
    let count = i32::try_from(votes.len()).unwrap_or(i32::MAX);
    let sum: i32 = votes.iter().sum();
    (2 * sum + count).div_euclid(2 * count)
}

/// How many of `episodes` have no grade in `grades`.
fn empty(episodes: &[Spot], grades: &Grades) -> usize {
    let without = episodes.iter();
    without.filter(|spot| !grades.contains_key(spot)).count()
}

/// Whether to offer the metagrades to a reader who looks at `shown`: more than half the `episodes` have no grade there,
/// and `meta` fills some of them.
pub fn offers_meta(episodes: &[Spot], shown: &Grades, meta: &Grades) -> bool {
    let missing = empty(episodes, shown);
    missing * 2 > episodes.len() && empty(episodes, meta) < missing
}

#[cfg(test)]
mod tests;
