/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.873556
+ Revised: 	2026/12/25 02:50:46.873556
*/

//! Which season to open, and what a season's own dates say of it.

use renar_model_api::{Episode, Season};
use renar_ui_shared::Words;
use renar_ui_watch::{air_text, is_future};

use crate::history::History;

/// The season the reader is at: the one of the last episode they watched, or the next when that was its last. The first
/// one when they have watched nothing.
pub fn default_season(seasons: &[Season], history: Option<&History>) -> Option<i32> {
    let first = seasons.first()?.season;
    let last = history.and_then(|history| history.watched.keys().next_back());
    let Some(&(season, episode)) = last else {
        return Some(first);
    };
    let Some(info) = seasons.iter().find(|info| info.season == season) else {
        return Some(first);
    };
    let next = seasons
        .iter()
        .map(|info| info.season)
        .find(|other| *other > season);
    Some(
        next.filter(|_| episode >= info.episode_count)
            .unwrap_or(season),
    )
}

/// The line of a season that hasn't begun: "Unaired" with its days. None for any other.
pub fn unaired(episodes: &[impl AsRef<Episode>], words: Words) -> Option<String> {
    let days = episodes
        .iter()
        .filter_map(|episode| episode.as_ref().air_date.as_deref());
    let mut days: Vec<_> = days.filter(|day| !day.is_empty()).collect();
    days.sort_unstable();
    let (first, last) = (*days.first()?, *days.last()?);
    if !is_future(Some(first)) {
        return None;
    }
    let from = air_text(first, words);
    let days = if first == last {
        from
    } else {
        format!("{from} – {}", air_text(last, words))
    };
    Some(format!("{} · {days}", words.tr("Unaired")))
}

#[cfg(test)]
mod tests {
    use renar_model_api::Season;

    use super::default_season;
    use crate::history::{History, Mark};

    fn seasons(counts: &[(i32, i32)]) -> Vec<Season> {
        let season = |&(season, episode_count): &(i32, i32)| Season {
            season,
            episode_count,
            ..Season::default()
        };
        counts.iter().map(season).collect()
    }

    fn watched(season: i32, episode: i32) -> History {
        let mut history = History::default();
        history.mark(&[(season, vec![episode])], Mark::Watched);
        history
    }

    #[test]
    fn the_season_of_the_last_watched_episode_opens() {
        let seasons = seasons(&[(1, 8), (2, 10)]);
        assert_eq!(default_season(&seasons, Some(&watched(2, 3))), Some(2));
    }

    #[test]
    fn after_a_season_s_last_episode_the_next_one_opens_if_there_is_one() {
        let seasons = seasons(&[(1, 8), (2, 10)]);
        assert_eq!(default_season(&seasons, Some(&watched(1, 8))), Some(2));
        assert_eq!(default_season(&seasons, Some(&watched(2, 10))), Some(2));
    }

    #[test]
    fn with_nothing_watched_or_an_unknown_season_the_first_one_opens() {
        let seasons = seasons(&[(0, 2), (1, 8)]);
        assert_eq!(default_season(&seasons, None), Some(0));
        assert_eq!(default_season(&seasons, Some(&watched(7, 1))), Some(0));
        assert_eq!(default_season(&[], None), None);
    }
}
