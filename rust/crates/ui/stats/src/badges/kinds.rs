/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 14:58:09.482869
+ Revised: 	2026/12/27 14:58:09.482869
*/

//! How the badges are told apart on their screen: by what earns them and by their metal. The best come first.

use renar_model_api::Badge;
use renar_platform_settings::Settings;

use super::words::{STREAK, YEAR, tier_of};
use crate::pieces::own_key;

/// Where the filter is kept; the reader's id follows each. Nothing picked is an empty text.
const KIND: &str = "renar.badges.kind";
const METAL: &str = "renar.badges.metal";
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

/// A tier, as it looks.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Metal {
    Gold,
    Silver,
    Bronze,
}

impl Metal {
    pub const ALL: [Self; 3] = [Self::Gold, Self::Silver, Self::Bronze];

    /// `None` for a badge that has no tiers.
    pub fn of(badge: &Badge) -> Option<Self> {
        match tier_of(badge)? {
            1 => Some(Self::Bronze),
            2 => Some(Self::Silver),
            3 => Some(Self::Gold),
            _ => None,
        }
    }

    /// Its name, a text to translate.
    pub const fn name(self) -> &'static str {
        match self {
            Self::Gold => "Gold",
            Self::Silver => "Silver",
            Self::Bronze => "Bronze",
        }
    }
}

/// The badges asked for; every one when nothing is picked.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct Filter {
    pub kind: Option<Kind>,
    pub metal: Option<Metal>,
}

impl Filter {
    /// The filter this account left on this device.
    pub fn restore(settings: &Settings) -> Self {
        let saved = |key| settings.get::<String>(&own_key(key)).unwrap_or_default();
        let (kind, metal) = (saved(KIND), saved(METAL));
        Self {
            kind: Kind::ALL.into_iter().find(|known| known.name() == kind),
            metal: Metal::ALL.into_iter().find(|known| known.name() == metal),
        }
    }

    /// Keeps it for the next time.
    pub fn save(self, settings: &Settings) {
        settings.set(&own_key(KIND), &self.kind.map_or("", Kind::name));
        settings.set(&own_key(METAL), &self.metal.map_or("", Metal::name));
    }

    pub fn takes(self, badge: &Badge) -> bool {
        let is_kind = self.kind.is_none_or(|kind| kind == Kind::of(badge));
        is_kind
            && self
                .metal
                .is_none_or(|metal| Some(metal) == Metal::of(badge))
    }

    /// Without what none of `badges` is: it was picked with others, or for somebody else's.
    pub fn among(self, badges: &[Vec<Badge>]) -> Self {
        let finds = |filter: Self| badges.iter().any(|tiers| filter.takes(&tiers[0]));
        let metal = self.metal;
        let kind = self.kind.filter(|_| {
            finds(Self {
                metal: None,
                ..self
            })
        });
        let kind = Self { kind, metal: None };
        let whole = Self { metal, ..kind };
        if finds(whole) { whole } else { kind }
    }
}

/// How good a badge is among all: the newest year, since its tier is the year, then by metal. A streak counts as the metal
/// its days are worth.
fn worth(badge: &Badge) -> i32 {
    match badge.code.as_str() {
        STREAK => match badge.tier {
            ..30 => 1,
            30..100 => 2,
            _ => 3,
        },
        _ => badge.tier,
    }
}

/// `badges`, the best first; of equals, in the order they came.
pub fn best_first(mut badges: Vec<Vec<Badge>>) -> Vec<Vec<Badge>> {
    badges.sort_by_key(|tiers| std::cmp::Reverse(worth(&tiers[0])));
    badges
}

/// The few a profile shows, of badges with the best first: one year, however many there are.
pub fn few(badges: &[Vec<Badge>]) -> Vec<Vec<Badge>> {
    let is_year = |tiers: &Vec<Badge>| tiers[0].code == YEAR;
    let year = badges.iter().find(|tiers| is_year(tiers));
    let others = badges.iter().filter(|tiers| !is_year(tiers));
    year.into_iter().chain(others).take(BEST).cloned().collect()
}

#[cfg(test)]
mod tests {
    use renar_model_api::Badge;

    use super::{Filter, Kind, Metal, best_first, few};

    fn badge(code: &str, tier: i32) -> Vec<Badge> {
        vec![Badge {
            code: code.to_owned(),
            tier,
            ..Badge::default()
        }]
    }

    fn named(badges: &[Vec<Badge>]) -> Vec<(&str, i32)> {
        let name = |tiers: &'_ Vec<Badge>| tiers[0].tier;
        let codes = badges.iter().map(|tiers| tiers[0].code.as_str());
        codes.zip(badges.iter().map(name)).collect()
    }

    #[test]
    fn the_best_come_first_and_a_profile_shows_five_with_one_year() {
        let badges = best_first(vec![
            badge("binge", 1),
            badge("year", 2026),
            badge("daily_streak", 100),
            badge("on_air", 2),
            badge("year", 2027),
            badge("finale", 3),
            badge("daily_streak", 7),
        ]);
        let expected = [
            ("year", 2027),
            ("daily_streak", 100),
            ("finale", 3),
            ("on_air", 2),
            ("binge", 1),
        ];
        assert_eq!(named(&few(&badges)), expected);
        assert_eq!(named(&badges)[1], ("year", 2026));
    }

    #[test]
    fn a_filter_takes_a_kind_and_a_metal() {
        let filter = Filter {
            kind: Some(Kind::Milestones),
            metal: Some(Metal::Gold),
        };
        let taken = [
            ("finale", 3),
            ("finale", 2),
            ("on_air", 3),
            ("year", 2026),
            ("night_owl", 3),
        ]
        .map(|(code, tier)| filter.takes(&badge(code, tier)[0]));
        assert_eq!(taken, [true, false, false, false, true]);
    }

    #[test]
    fn a_filter_that_would_show_nothing_lets_go() {
        let badges = [badge("binge", 1), badge("on_air", 3)];
        let among = |kind, metal| {
            let filter = Filter { kind, metal }.among(&badges);
            (filter.kind, filter.metal)
        };
        let (binge, gold) = (Some(Kind::Binge), Some(Metal::Gold));
        assert_eq!(among(binge, gold), (binge, None));
        assert_eq!(among(Some(Kind::Milestones), gold), (None, gold));
        assert_eq!(among(None, Some(Metal::Silver)), (None, None));
        assert_eq!(among(Some(Kind::OnAir), gold), (Some(Kind::OnAir), gold));
    }
}
