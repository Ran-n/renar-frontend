/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/29 11:55:59.528917
+ Revised: 	2026/12/29 15:35:26.338581
*/

//! The levels a badge goes through, as the server numbers them: what each is called and looks like. Which level a count
//! is worth, and the highest one a show allows, are the server's to say.

use renar_model_api::Badge;

/// Its tiers are days in a row, each worth a level the server calls its rank.
pub const STREAK: &str = "daily_streak";
/// Its tier is the year.
pub const YEAR: &str = "year";

/// How good a badge is, as it looks.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Level {
    Unranked,
    Wood,
    Iron,
    Bronze,
    Silver,
    Gold,
    Platinum,
    Emerald,
    Ruby,
    Diamond,
    /// The secret one: nothing on screen names it to somebody who isn't looking at one that was earned.
    Eclipse,
}

/// Its tier; `None` for a streak and a year, whose number says something else.
pub fn tier_of(badge: &Badge) -> Option<i32> {
    let counts_something_else = [STREAK, YEAR].contains(&badge.code.as_str());
    (!counts_something_else).then_some(badge.tier)
}

/// The number of its level: the rank of a streak, the tier of the others.
pub fn number(badge: &Badge) -> Option<i32> {
    match badge.code.as_str() {
        STREAK => badge.rank,
        _ => tier_of(badge),
    }
}

impl Level {
    /// The lowest first: the server's 1 is the first of them.
    pub const LADDER: [Self; 11] = [
        Self::Unranked,
        Self::Wood,
        Self::Iron,
        Self::Bronze,
        Self::Silver,
        Self::Gold,
        Self::Platinum,
        Self::Emerald,
        Self::Ruby,
        Self::Diamond,
        Self::Eclipse,
    ];

    /// `None` for a year, which has no level, and for a level newer than this version.
    pub fn of(badge: &Badge) -> Option<Self> {
        let place = usize::try_from(number(badge)?.checked_sub(1)?).ok()?;
        Self::LADDER.get(place).copied()
    }

    /// Its name, a text to translate.
    pub const fn name(self) -> &'static str {
        match self {
            Self::Unranked => "Unranked",
            Self::Wood => "Wood",
            Self::Iron => "Iron",
            Self::Bronze => "Bronze",
            Self::Silver => "Silver",
            Self::Gold => "Gold",
            Self::Platinum => "Platinum",
            Self::Emerald => "Emerald",
            Self::Ruby => "Ruby",
            Self::Diamond => "Diamond",
            Self::Eclipse => "Eclipse",
        }
    }

    /// Its name on a badge that has everything its show allows, a text to translate. Each is a text of its own, because
    /// "complete" agrees with the level in most languages.
    pub const fn complete(self) -> &'static str {
        match self {
            Self::Unranked => "Unranked, complete",
            Self::Wood => "Wood complete",
            Self::Iron => "Iron complete",
            Self::Bronze => "Bronze complete",
            Self::Silver => "Silver complete",
            Self::Gold => "Gold complete",
            Self::Platinum => "Platinum complete",
            Self::Emerald => "Emerald complete",
            Self::Ruby => "Ruby complete",
            Self::Diamond => "Diamond complete",
            Self::Eclipse => "Eclipse complete",
        }
    }

    /// The class with its colours.
    pub const fn look(self) -> &'static str {
        match self {
            Self::Unranked => "stats-unranked",
            Self::Wood => "stats-wood",
            Self::Iron => "stats-iron",
            Self::Bronze => "stats-bronze",
            Self::Silver => "stats-silver",
            Self::Gold => "stats-gold",
            Self::Platinum => "stats-platinum",
            Self::Emerald => "stats-emerald",
            Self::Ruby => "stats-ruby",
            Self::Diamond => "stats-diamond",
            Self::Eclipse => "stats-eclipse",
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::Badge;
    use renar_model_i18n::Lang;

    use super::Level;

    #[test]
    fn a_tier_is_its_place_on_the_ladder() {
        let level = |code: &str, tier| {
            Level::of(&Badge {
                code: code.to_owned(),
                tier,
                ..Badge::default()
            })
        };
        assert_eq!(level("on_air", 1), Some(Level::Unranked));
        assert_eq!(level("binge", 6), Some(Level::Gold));
        assert_eq!(level("finale", 11), Some(Level::Eclipse));
        for (code, tier) in [
            ("finale", 0),
            ("finale", 12),
            ("finale", i32::MIN),
            ("daily_streak", 7),
            ("year", 2026),
        ] {
            assert_eq!(level(code, tier), None, "{code} {tier}");
        }
    }

    #[test]
    fn a_streak_has_the_level_of_its_rank() {
        let streak = |rank| {
            Level::of(&Badge {
                code: "daily_streak".to_owned(),
                tier: 100,
                rank,
                ..Badge::default()
            })
        };
        assert_eq!(streak(Some(6)), Some(Level::Gold));
        assert_eq!(streak(None), None);
    }

    #[test]
    fn every_level_is_said_in_every_language() {
        for level in Level::LADDER {
            for lang in Lang::ALL.into_iter().filter(|lang| *lang != Lang::English) {
                assert_ne!(lang.tr(level.complete()), level.complete(), "{lang:?}");
            }
        }
        assert_eq!(Lang::Galician.tr(Level::Unranked.name()), "Sen rango");
    }
}
