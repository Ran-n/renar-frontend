/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 05:31:36.407171
+ Revised: 	2026/12/27 15:55:40.304915
*/

//! Which grades each source of the grid gives, and when the metagrades are offered.

use std::collections::BTreeMap;
use std::rc::Rc;

use renar_model_api::{Episode, WatchedEpisode};

use super::{From, Grades, Known, META, SOURCES, Source, mean, offered, offers_meta, picked};
use crate::history::{History, Spot};
use crate::page::{Answer, EpisodeList};

const OWN: usize = 0;
const RENAR: usize = 1;
const MEAN: usize = 2;
const TMDB: usize = 3;

/// A series of one season: what its episodes, Renar's readers and the reader gave, by episode.
struct Series {
    seasons: BTreeMap<i32, Answer<EpisodeList>>,
    history: Answer<History>,
    asked: BTreeMap<&'static str, Answer<Grades>>,
}

impl Series {
    fn new(tmdb: &[Option<i32>], renar: &[(i32, i32)], own: &[(i32, i32)]) -> Self {
        let episode = |(&vote_average, episode)| {
            Rc::new(Episode {
                season: 1,
                episode,
                vote_average,
                ..Episode::default()
            })
        };
        let episodes = tmdb.iter().zip(1..).map(episode).collect();
        let watched = own.iter().map(|&(episode, rating)| {
            let seen = WatchedEpisode {
                season: 1,
                episode,
                rating: Some(rating),
                ..WatchedEpisode::default()
            };
            ((1, episode), seen)
        });
        Self {
            seasons: BTreeMap::from([(1, Answer::Came(Rc::new(episodes)))]),
            history: Answer::Came(History {
                watched: watched.collect(),
                ..History::default()
            }),
            asked: BTreeMap::from([("renar", Answer::Came(first_season(renar)))]),
        }
    }

    fn grades(&self, source: &Source, sources: &[Source]) -> Answer<Grades> {
        let known = Known {
            seasons: &self.seasons,
            history: &self.history,
            asked: &self.asked,
        };
        known.grades(source, sources)
    }
}

fn first_season(grades: &[(i32, i32)]) -> Grades {
    let grades = grades.iter();
    grades
        .map(|&(episode, grade)| ((1, episode), grade))
        .collect()
}

fn came(grades: &[(i32, i32)]) -> Answer<Grades> {
    Answer::Came(first_season(grades))
}

#[test]
fn each_source_gives_its_own_grades_and_nobody_s_vote_is_none() {
    let series = Series::new(&[Some(70), Some(0), None], &[(2, 81)], &[(3, 12)]);
    let grades = |at: usize| series.grades(&SOURCES[at], &SOURCES);
    assert_eq!(grades(TMDB), came(&[(1, 70)]));
    assert_eq!(grades(RENAR), came(&[(2, 81)]));
    assert_eq!(grades(OWN), came(&[(3, 12)]));
}

#[test]
fn overall_takes_a_vote_from_each_source_that_grades_the_episode_and_none_from_the_reader() {
    let series = Series::new(
        &[Some(70), Some(60), None, None],
        &[(1, 81), (3, 90)],
        &[(1, 1), (4, 1)],
    );
    let overall = series.grades(&SOURCES[MEAN], &SOURCES);
    assert_eq!(overall, came(&[(1, 76), (2, 60), (3, 90)]));
}

#[test]
fn a_source_added_to_the_list_votes_by_itself() {
    let other = Source {
        key: "other",
        name: "Other",
        label: "Other",
        shows: true,
        votes: true,
        from: From::Episodes(|_| Some(100)),
    };
    let sources: Vec<_> = SOURCES.iter().copied().chain([other]).collect();
    let series = Series::new(&[Some(70), None], &[(1, 70)], &[]);
    let overall = series.grades(&sources[MEAN], &sources);
    assert_eq!(overall, came(&[(1, 80), (2, 100)]));
}

#[test]
fn the_metagrades_wait_for_every_vote_and_fail_with_any() {
    let mut series = Series::new(&[Some(70)], &[], &[]);
    series.asked.clear();
    let overall = |series: &Series| series.grades(&SOURCES[MEAN], &SOURCES);
    assert_eq!(overall(&series), Answer::Waiting);
    series.asked.insert("renar", Answer::Failed);
    assert_eq!(overall(&series), Answer::Failed);
}

#[test]
fn a_mean_is_the_nearest_whole_grade() {
    assert_eq!(mean(&[70]), 70);
    assert_eq!(mean(&[70, 71]), 71);
    assert_eq!(mean(&[70, 70, 71]), 70);
}

#[test]
fn the_metagrades_are_offered_only_for_a_mostly_empty_grid_that_they_fill_better() {
    let episodes: Vec<Spot> = (1..=4).map(|episode| (1, episode)).collect();
    let graded = |count: i32| {
        let grades = (1..=count).map(|episode| (episode, 70));
        first_season(&grades.collect::<Vec<_>>())
    };
    let offered = |shown, overall| offers_meta(&episodes, &graded(shown), &graded(overall));
    assert!(!offered(4, 4));
    assert!(!offered(2, 4), "half of it is empty, not more");
    assert!(offered(1, 4) && offered(0, 1));
    assert!(!offered(1, 1), "they are just as empty");
    assert!(!offers_meta(&[], &graded(0), &graded(4)));
}

#[test]
fn a_pick_is_found_again_unless_it_can_t_be_shown() {
    let shown = |entry| offered(entry).map(|source| source.name).collect::<Vec<_>>();
    assert_eq!(shown(Some(7)), ["Mine", "Renar's", "Metagrades"]);
    assert_eq!(shown(None), ["Renar's", "Metagrades"]);
    assert_eq!(picked("tmdb", None).name, "Renar's", "it only votes");
    assert_eq!(picked(META, None).name, "Metagrades");
    assert_eq!(picked("own", Some(7)).name, "Mine");
    assert_eq!(picked("own", None).name, "Renar's");
    assert_eq!(picked("gone", Some(7)).name, "Renar's");
}

#[test]
fn every_source_is_kept_under_a_key_of_its_own() {
    let keys: std::collections::BTreeSet<_> = SOURCES.iter().map(|source| source.key).collect();
    assert_eq!(keys.len(), SOURCES.len());
}
