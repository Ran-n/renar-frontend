/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.873556
+ Revised: 	2026/12/29 16:29:20.831548
*/

//! Which season to open, and what a season's own dates say of it.

use renar_model_api::{Episode, Season};
use renar_ui_shared::Words;
use renar_ui_watch::{air_text, is_future, is_leaked};

use crate::history::History;

/// The season the reader is at: the one of their `next` episode, which the server knows. Without it, the one of the last
/// episode they watched, or the one after when they watched as many as it has: an episode's number says nothing of that,
/// since some series number a season on from the one before. The first one when they have watched nothing.
pub fn default_season(
    seasons: &[Season],
    history: Option<&History>,
    next: Option<i32>,
) -> Option<i32> {
    let first = seasons.first()?.season;
    let listed = |season: &i32| seasons.iter().any(|info| info.season == *season);
    if let Some(next) = next.filter(listed) {
        return Some(next);
    }
    let last = history.and_then(|history| history.watched.keys().next_back());
    let Some(&(season, _)) = last else {
        return Some(first);
    };
    let Some(info) = seasons.iter().find(|info| info.season == season) else {
        return Some(first);
    };
    let next = seasons
        .iter()
        .map(|info| info.season)
        .find(|other| *other > season);
    let watched = history.map_or(0, |history| history.watched_in(season));
    let is_whole = i32::try_from(watched).is_ok_and(|watched| watched >= info.episode_count);
    Some(next.filter(|_| is_whole).unwrap_or(season))
}

/// Those of the catalog's `seasons` that come before `season`. Not every series numbers them one by one, and some do by
/// the year.
pub fn before(seasons: &[i32], season: i32) -> Vec<i32> {
    let earlier = 1..season; // the specials come before nothing
    let numbers = seasons.iter().copied();
    numbers.filter(|number| earlier.contains(number)).collect()
}

/// The line of a season that hasn't begun: "Unaired" with its days. None for any other, and once one of its episodes
/// leaked: the reader has something to watch, and each episode says its own day.
pub fn unaired(episodes: &[impl AsRef<Episode>], words: Words) -> Option<String> {
    if episodes.iter().any(|episode| is_leaked(episode.as_ref())) {
        return None;
    }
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

    use super::{before, default_season};
    use crate::history::{History, Mark};

    fn seasons(counts: &[(i32, i32)]) -> Vec<Season> {
        let season = |&(season, episode_count): &(i32, i32)| Season {
            season,
            episode_count,
            ..Season::default()
        };
        counts.iter().map(season).collect()
    }

    fn watched(season: i32, episodes: impl IntoIterator<Item = i32>) -> History {
        let mut history = History::default();
        let lot = (season, episodes.into_iter().collect());
        history.mark(&[lot], Mark::Watched);
        history
    }

    #[test]
    fn the_season_of_the_last_watched_episode_opens() {
        let seasons = seasons(&[(1, 8), (2, 10)]);
        assert_eq!(
            default_season(&seasons, Some(&watched(2, [3])), None),
            Some(2)
        );
    }

    #[test]
    fn after_a_season_s_last_episode_the_next_one_opens_if_there_is_one() {
        let seasons = seasons(&[(1, 8), (2, 10)]);
        let after = |history: &History| default_season(&seasons, Some(history), None);
        assert_eq!(after(&watched(1, 1..=8)), Some(2));
        assert_eq!(after(&watched(2, 1..=10)), Some(2));
    }

    /// The second season's episodes were 13 to 24: after the first of them its number was past the count.
    #[test]
    fn a_season_numbered_on_from_the_one_before_isn_t_over_at_its_first_episode() {
        let seasons = seasons(&[(1, 12), (2, 12), (3, 12)]);
        let after = |history: &History, next| default_season(&seasons, Some(history), next);
        assert_eq!(after(&watched(2, [13]), None), Some(2));
        assert_eq!(after(&watched(2, 13..=24), None), Some(3));
        assert_eq!(after(&watched(2, [13]), Some(2)), Some(2));
        assert_eq!(after(&watched(2, [24]), Some(3)), Some(3), "some skipped");
        let beyond = after(&watched(2, [13]), Some(9));
        assert_eq!(beyond, Some(2), "the catalog has no such season");
    }

    /// A series that starts at its third season asked for two that aren't there, and offered nothing.
    #[test]
    fn the_seasons_before_one_are_the_catalog_s_own() {
        assert_eq!(before(&[0, 3, 5, 6], 6), [3, 5]);
        assert_eq!(before(&[0, 3, 5, 6], 3), [0; 0]);
        assert_eq!(before(&[2019, 2020], 2020), [2019]);
    }

    #[test]
    fn with_nothing_watched_or_an_unknown_season_the_first_one_opens() {
        let seasons = seasons(&[(0, 2), (1, 8)]);
        assert_eq!(default_season(&seasons, None, None), Some(0));
        assert_eq!(
            default_season(&seasons, Some(&watched(7, [1])), None),
            Some(0)
        );
        assert_eq!(default_season(&[], None, None), None);
    }
}
