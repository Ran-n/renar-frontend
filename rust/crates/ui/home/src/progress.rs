/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:29.623568
+ Revised: 	2026/12/28 16:33:08.912660
*/

//! How far a series is, how Home draws it, and how many rows fit under the large card.

use renar_model_api::{Entry, Seen, User};

/// How the two figures, the season's and the whole series', are drawn.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum ProgressStyle {
    /// One ring inside the other, the free one.
    #[default]
    Rings,
    /// A bar in two halves.
    Capsule,
    /// Two percentages.
    Chips,
}

impl ProgressStyle {
    /// All of them, in the order the setting lists them.
    pub const ALL: [Self; 3] = [Self::Rings, Self::Capsule, Self::Chips];

    /// The server's word for it.
    #[must_use]
    pub const fn wire(self) -> &'static str {
        match self {
            Self::Rings => "rings",
            Self::Capsule => "capsule",
            Self::Chips => "chips",
        }
    }

    /// Its name in English, a text to translate.
    #[must_use]
    pub const fn label(self) -> &'static str {
        match self {
            Self::Rings => "Rings",
            Self::Capsule => "Capsule bar",
            Self::Chips => "Percent chips",
        }
    }

    /// Whether picking it needs premium.
    #[must_use]
    pub const fn needs_premium(self) -> bool {
        !matches!(self, Self::Rings)
    }

    /// The one `user` sees: their choice while they have premium.
    #[must_use]
    pub fn of(user: &User) -> Self {
        let chosen = Self::ALL
            .into_iter()
            .find(|style| style.wire() == user.home_progress_style);
        chosen.filter(|_| user.is_premium).unwrap_or_default()
    }
}

fn share(done: i32, total: Option<i32>) -> Option<f64> {
    let total = total.filter(|&total| total > 0)?;
    Some((f64::from(done) / f64::from(total)).min(1.0))
}

/// How much of the next episode's season is watched, 0 to 1: the episodes before it are. `None` when the season's size
/// is unknown.
#[must_use]
pub fn season_share(entry: &Entry) -> Option<f64> {
    let before = (entry.next_episode.unwrap_or(1) - 1).max(0);
    share(before, entry.next_season_total_episodes)
}

/// How much of the whole series is watched, 0 to 1, of the episodes that have aired. `None` when their number is unknown.
#[must_use]
pub fn series_share(entry: &Entry) -> Option<f64> {
    entry.episodes().map(Seen::share)
}

/// `share` as a whole percentage: 100 only for all of it.
#[must_use]
pub fn percent(share: f64) -> String {
    let most = if share < 1.0 { 99.0 } else { 100.0 };
    format!("{:.0}%", (share * 100.0).round_ties_even().min(most))
}

/// Entries asked for: more than the tallest screen shows.
pub const MOST: usize = 20;

/// What of the window isn't the list: the two bars, and the list's own edges.
const AROUND: i32 = 56 + 72 + 6 + 12;
const HERO: i32 = 216;
const LABEL: i32 = 24;
const ROW: i32 = 76;
const FOOTER: i32 = 40;
const GAP: i32 = 10;

/// The window's height until the page tells it.
pub(crate) const USUAL_HEIGHT: i32 = 850;

fn rows_in(height: i32) -> usize {
    usize::try_from(height.div_euclid(ROW + GAP)).unwrap_or(0)
}

/// The rows under the large card that leave "See full library" on a window `height` pixels tall.
#[must_use]
pub fn rows_under_hero(height: i32) -> usize {
    rows_in(height - AROUND - HERO - LABEL - FOOTER - 2 * GAP).min(MOST - 1)
}

/// The same without the large card: at least one.
#[must_use]
pub fn rows_alone(height: i32) -> usize {
    rows_in(height - AROUND - FOOTER).clamp(1, MOST)
}

#[cfg(test)]
mod tests {
    use renar_model_api::User;
    use serde_json::json;

    use super::*;
    use crate::testing::entry;

    #[test]
    fn a_choice_counts_only_with_premium() {
        let user = |style: &str, is_premium| User {
            home_progress_style: style.into(),
            is_premium,
            ..User::default()
        };
        assert_eq!(
            ProgressStyle::of(&user("chips", true)),
            ProgressStyle::Chips
        );
        assert_eq!(
            ProgressStyle::of(&user("chips", false)),
            ProgressStyle::Rings
        );
        assert_eq!(ProgressStyle::of(&user("", true)), ProgressStyle::Rings);
    }

    #[test]
    fn the_episodes_before_the_next_one_are_watched() {
        let season = |next, total| {
            season_share(&entry(
                &json!({"next_episode": next, "next_season_total_episodes": total}),
            ))
        };
        assert_eq!(season(Some(6), Some(10)), Some(0.5));
        assert_eq!(season(None, Some(10)), Some(0.0));
        assert_eq!(season(Some(0), Some(10)), Some(0.0));
        assert_eq!(season(Some(12), Some(10)), Some(1.0));
        assert_eq!(season(Some(6), None), None);
        assert_eq!(season(Some(6), Some(0)), None);
    }

    #[test]
    fn a_series_is_never_more_than_whole() {
        let series = |watched, total| {
            series_share(&entry(
                &json!({"episodes_watched": watched, "total_episodes": total}),
            ))
        };
        assert_eq!(series(9, Some(18)), Some(0.5));
        assert_eq!(series(40, Some(18)), Some(1.0));
        assert_eq!(series(9, None), None);
    }

    #[test]
    fn an_episode_that_hasnt_aired_isnt_missing_from_the_series() {
        let show = json!({
            "episodes_watched": 9, "total_episodes": 18, "episodes_aired": 12, "episodes_left": 3
        });
        assert_eq!(series_share(&entry(&show)), Some(0.75));
    }

    #[test]
    fn a_percentage_is_whole() {
        assert_eq!(percent(0.324), "32%");
        assert_eq!(percent(1.0), "100%");
        assert_eq!(percent(0.0), "0%");
        assert_eq!(percent(299.0 / 300.0), "99%", "one is left");
    }

    #[test]
    fn a_taller_window_shows_more_rows_up_to_what_was_asked_for() {
        assert_eq!(rows_under_hero(USUAL_HEIGHT), 4);
        assert_eq!(rows_alone(USUAL_HEIGHT), 7);
        assert_eq!((rows_under_hero(100), rows_alone(100)), (0, 1));
        assert_eq!((rows_under_hero(9000), rows_alone(9000)), (19, 20));
        for height in 300..2000 {
            assert!(rows_under_hero(height) <= rows_under_hero(height + 1));
        }
    }
}
