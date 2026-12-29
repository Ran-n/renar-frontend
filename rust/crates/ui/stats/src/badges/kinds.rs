/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 14:58:09.482869
+ Revised: 	2026/12/29 15:35:25.928701
*/

//! How the badges are told apart on their screen: by what earns them and by their level. The best come first.

use renar_model_api::Badge;
use renar_platform_settings::Settings;

use super::level::{Level, STREAK, YEAR, number};
use crate::pieces::own_key;

/// Where the filter is kept; the reader's id follows each. Nothing picked is an empty text.
const KIND: &str = "renar.badges.kind";
const LEVEL: &str = "renar.badges.metal";
/// The badges on a profile.
const BEST: usize = 5;

/// A row of the screen.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Kind {
    OnAir,
    Binge,
    /// Those not about one series.
    Milestones,
}

impl Kind {
    pub const ALL: [Self; 3] = [Self::OnAir, Self::Binge, Self::Milestones];

    pub fn of(badge: &Badge) -> Self {
        match badge.code.as_str() {
            "on_air" => Self::OnAir,
            "binge" => Self::Binge,
            _ => Self::Milestones,
        }
    }

    /// Its name, a text to translate.
    pub const fn name(self) -> &'static str {
        match self {
            Self::OnAir => "On air",
            Self::Binge => "Binge",
            Self::Milestones => "Milestones",
        }
    }
}

/// The badges asked for; every one when nothing is picked.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct Filter {
    pub kind: Option<Kind>,
    pub level: Option<Level>,
}

impl Filter {
    /// The filter this account left on this device.
    pub fn restore(settings: &Settings) -> Self {
        let saved = |key| settings.get::<String>(&own_key(key)).unwrap_or_default();
        let (kind, level) = (saved(KIND), saved(LEVEL));
        Self {
            kind: Kind::ALL.into_iter().find(|known| known.name() == kind),
            level: Level::LADDER
                .into_iter()
                .find(|known| known.name() == level),
        }
    }

    /// Keeps it for the next time.
    pub fn save(self, settings: &Settings) {
        settings.set(&own_key(KIND), &self.kind.map_or("", Kind::name));
        settings.set(&own_key(LEVEL), &self.level.map_or("", Level::name));
    }

    pub fn takes(self, badge: &Badge) -> bool {
        let is_kind = self.kind.is_none_or(|kind| kind == Kind::of(badge));
        is_kind
            && self
                .level
                .is_none_or(|level| Some(level) == Level::of(badge))
    }

    /// Without what none of `badges` is: it was picked with others, or for somebody else's.
    pub fn among(self, badges: &[Vec<Badge>]) -> Self {
        let finds = |filter: Self| badges.iter().any(|tiers| filter.takes(&tiers[0]));
        let level = self.level;
        let kind = self.kind.filter(|_| {
            finds(Self {
                level: None,
                ..self
            })
        });
        let kind = Self { kind, level: None };
        let whole = Self { level, ..kind };
        if finds(whole) { whole } else { kind }
    }
}

/// How good a badge is among all: the newest year, since its tier is the year, then by level, and of one level those that
/// are complete.
fn worth(badge: &Badge) -> (i32, bool) {
    let level = if badge.code == YEAR {
        Some(badge.tier)
    } else {
        number(badge)
    };
    (level.unwrap_or_default(), badge.is_complete)
}

/// `badges`, the best first; of equals, in the order they came.
pub fn best_first(mut badges: Vec<Vec<Badge>>) -> Vec<Vec<Badge>> {
    badges.sort_by_key(|tiers| std::cmp::Reverse(worth(&tiers[0])));
    badges
}

/// The few a profile shows, of badges with the best first: one year and one streak, however many there are.
pub fn few(badges: &[Vec<Badge>]) -> Vec<Vec<Badge>> {
    let first_of = |code| badges.iter().position(|tiers| tiers[0].code == code);
    let (year, streak) = (first_of(YEAR), first_of(STREAK));
    let is_shown = |&(place, tiers): &(usize, &Vec<Badge>)| match tiers[0].code.as_str() {
        YEAR => Some(place) == year,
        STREAK => Some(place) == streak,
        _ => true,
    };
    let shown = badges.iter().enumerate().filter(is_shown);
    shown.map(|(_, tiers)| tiers.clone()).take(BEST).collect()
}

#[cfg(test)]
mod tests {
    use renar_model_api::Badge;

    use super::{Filter, Kind, Level, best_first, few};

    fn badge(code: &str, tier: i32) -> Vec<Badge> {
        vec![Badge {
            code: code.to_owned(),
            tier,
            ..Badge::default()
        }]
    }

    fn streak(days: i32, rank: i32) -> Vec<Badge> {
        let mut tiers = badge("daily_streak", days);
        tiers[0].rank = Some(rank);
        tiers
    }

    fn named(badges: &[Vec<Badge>]) -> Vec<(&str, i32)> {
        let name = |tiers: &'_ Vec<Badge>| tiers[0].tier;
        let codes = badges.iter().map(|tiers| tiers[0].code.as_str());
        codes.zip(badges.iter().map(name)).collect()
    }

    #[test]
    fn the_best_come_first_and_a_profile_shows_five_with_one_year_and_one_streak() {
        let badges = best_first(vec![
            badge("binge", 1),
            badge("year", 2026),
            streak(100, 6),
            badge("on_air", 5),
            badge("year", 2027),
            badge("finale", 7),
            streak(60, 5),
        ]);
        let expected = [
            ("year", 2027),
            ("finale", 7),
            ("daily_streak", 100),
            ("on_air", 5),
            ("binge", 1),
        ];
        assert_eq!(named(&few(&badges)), expected);
        assert_eq!(named(&badges)[1], ("year", 2026));
    }

    #[test]
    fn of_one_level_the_complete_come_first() {
        let mut whole = badge("on_air", 6);
        whole[0].is_complete = true;
        let badges = best_first(vec![streak(100, 6), whole, badge("premiere_night", 11)]);
        let expected = [("premiere_night", 11), ("on_air", 6), ("daily_streak", 100)];
        assert_eq!(named(&badges), expected);
    }

    #[test]
    fn a_filter_takes_a_kind_and_a_level() {
        let filter = Filter {
            kind: Some(Kind::Milestones),
            level: Some(Level::Gold),
        };
        let taken = [
            ("finale", 6),
            ("finale", 5),
            ("on_air", 6),
            ("year", 2026),
            ("night_owl", 6),
        ]
        .map(|(code, tier)| filter.takes(&badge(code, tier)[0]));
        assert_eq!(taken, [true, false, false, false, true]);
        assert!(filter.takes(&streak(100, 6)[0]) && !filter.takes(&streak(60, 5)[0]));
    }

    #[test]
    fn a_filter_that_would_show_nothing_lets_go() {
        let badges = [badge("binge", 4), badge("on_air", 6)];
        let among = |kind, level| {
            let filter = Filter { kind, level }.among(&badges);
            (filter.kind, filter.level)
        };
        let (binge, gold) = (Some(Kind::Binge), Some(Level::Gold));
        assert_eq!(among(binge, gold), (binge, None));
        assert_eq!(among(Some(Kind::Milestones), gold), (None, gold));
        assert_eq!(among(None, Some(Level::Silver)), (None, None));
        assert_eq!(among(Some(Kind::OnAir), gold), (Some(Kind::OnAir), gold));
    }
}
