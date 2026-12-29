/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:36.853240
+ Revised: 	2026/12/29 18:00:34.804666
*/

//! What each badge is called, its level and why it was earned, and one place on the shelf for each however many of its
//! tiers somebody has.

use renar_model_api::{Badge, MyBadge};
use renar_model_i18n::{Lang, fill};

use super::level::{Level, STREAK, YEAR, tier_of};

const BINGE: &str = "binge";

/// `mine` as everybody sees it.
pub fn public(mine: MyBadge) -> Badge {
    Badge {
        id: mine.id,
        code: mine.code,
        tier: mine.tier,
        count: mine.count,
        earned_at: mine.earned_at,
        title: mine.title,
        rank: mine.rank,
        days: mine.days,
        top_tier: mine.top_tier,
        is_complete: mine.is_complete,
        most_watched: mine.most_watched,
    }
}

/// What it is called. One newer than this version shows its code in words, never a blank.
pub fn name(badge: &Badge, lang: Lang) -> String {
    let known = match badge.code.as_str() {
        "on_air" => "On air",
        BINGE => "Binge",
        "premiere_night" => "Premiere night",
        "finale" => "Finale",
        "time_traveller" => "Time Traveller",
        "fresh_from_the_future" => "Fresh from the Future",
        STREAK => "Daily streak",
        YEAR => "All year round",
        code => return capitalized(&code.replace('_', " ")),
    };
    lang.tr(known).to_owned()
}

fn capitalized(text: &str) -> String {
    let mut letters = text.chars();
    let first = letters.next().map(char::to_uppercase);
    let rest = letters.as_str().to_lowercase();
    first.into_iter().flatten().chain(rest.chars()).collect()
}

/// "Gold", or "Gold complete" with everything its show allows; `None` for a badge without levels.
pub fn level_name(badge: &Badge, lang: Lang) -> Option<String> {
    let level = Level::of(badge)?;
    let name = if badge.is_complete {
        level.complete()
    } else {
        level.name()
    };
    Some(lang.tr(name).to_owned())
}

/// That its show goes no higher; `None` while it does. It never names a level that isn't there yet, which may be the
/// secret one.
pub fn top_reached(badge: &Badge, lang: Lang) -> Option<String> {
    let level = Level::of(badge)?;
    let is_top = badge.top_tier.is_some_and(|top| badge.tier >= top);
    let text = lang.tr("{level} is the top level for this show");
    is_top.then(|| fill(text, &[("level", lang.tr(level.name()))]))
}

/// The sentence for one, and for more.
fn sentences(code: &str) -> Option<[&'static str; 2]> {
    Some(match code {
        "on_air" => [
            "An episode within a day of airing",
            "{n} episodes within a day of airing",
        ],
        BINGE => ["An episode in 24 hours", "{n} episodes in 24 hours"],
        "premiere_night" => [
            "A season premiere within a day of airing",
            "Season premieres of {n} shows within a day of airing",
        ],
        "finale" => [
            "A series finale within a day of airing",
            "{n} series finales within a day of airing",
        ],
        "time_traveller" => [
            "An episode before its air date",
            "{n} episodes before their air date",
        ],
        "fresh_from_the_future" => [
            "An episode within 24 hours of getting out early",
            "{n} episodes within 24 hours of getting out early",
        ],
        STREAK => ["{n} day in a row", "{n} days in a row"],
        YEAR => ["Watching in every month of the year"; 2],
        _ => return None,
    })
}

/// Why it was earned; empty for one this version doesn't know.
pub fn reason(badge: &Badge, lang: Lang) -> String {
    let Some([one, more]) = sentences(&badge.code) else {
        return String::new();
    };
    let days = badge.days.unwrap_or(1);
    let text = match badge.count {
        1 => one,
        _ if badge.code == BINGE && days > 1 => "{n} episodes in {days} days",
        _ => more,
    };
    let (count, days) = (badge.count.to_string(), days.to_string());
    fill(lang.tr(text), &[("n", &count), ("days", &days)])
}

/// The title or the year it was earned with, if it is about one.
pub fn about(badge: &Badge) -> Option<String> {
    if badge.code == YEAR {
        return Some(badge.tier.to_string());
    }
    badge.title.as_ref().map(|title| title.title.clone())
}

/// The line under its name on the shelf: the title, or how much it took.
pub fn caption(badge: &Badge, lang: Lang) -> String {
    about(badge).unwrap_or_else(|| reason(badge, lang))
}

/// The badges as the shelf shows them, in the server's order: the tiers of one badge about one title together, the highest
/// first and the only one that can be complete. Every milestone of the streak and every year stands on its own.
pub fn grouped(badges: Vec<Badge>) -> Vec<Vec<Badge>> {
    let subject = |badge: &Badge| match tier_of(badge) {
        None => Some(i64::from(badge.tier)),
        Some(_) => badge.title.as_ref().map(|title| title.id),
    };
    let mut groups: Vec<Vec<Badge>> = Vec::new();
    for badge in badges {
        let same = groups.iter_mut().find(|group| {
            let first = &group[0];
            first.code == badge.code && subject(first) == subject(&badge)
        });
        match same {
            Some(group) => group.push(badge),
            None => groups.push(vec![badge]),
        }
    }
    for group in &mut groups {
        group.sort_by_key(|badge| std::cmp::Reverse(badge.tier));
        for lower in group.iter_mut().skip(1) {
            lower.is_complete = false;
        }
    }
    groups
}

#[cfg(test)]
mod tests {
    use renar_model_api::Badge;
    use renar_model_i18n::Lang;

    use super::{caption, grouped, level_name, name, reason, top_reached};

    fn badge(code: &str, tier: i32, title: Option<i64>) -> Badge {
        serde_json::from_value(serde_json::json!({
            "id": 1, "code": code, "tier": tier, "count": tier, "earned_at": "2026-12-24T20:00:00Z", "is_complete": false,
            "title": title.map(|id| serde_json::json!({"id": id, "title": "Winter Meridian"}))
        }))
        .expect("a badge")
    }

    #[test]
    fn a_badge_has_one_place_with_its_highest_tier_first() {
        let groups = grouped(vec![
            badge("binge", 1, Some(7)),
            badge("on_air", 1, None),
            badge("binge", 3, Some(7)),
            badge("binge", 1, Some(8)),
        ]);
        let tiers: Vec<Vec<_>> = groups
            .iter()
            .map(|group| group.iter().map(|badge| badge.tier).collect())
            .collect();
        assert_eq!(tiers, [vec![3, 1], vec![1], vec![1]]);
    }

    #[test]
    fn every_milestone_of_the_streak_stands_alone() {
        let groups = grouped(vec![
            badge("daily_streak", 7, None),
            badge("daily_streak", 30, None),
        ]);
        assert_eq!(groups.len(), 2);
        let ranked = Badge {
            rank: Some(4),
            ..groups[1][0].clone()
        };
        let said = [
            level_name(&ranked, Lang::English),
            Some(caption(&ranked, Lang::English)),
        ];
        assert_eq!(
            said.map(Option::unwrap_or_default),
            ["Bronze", "30 days in a row"]
        );
    }

    #[test]
    fn a_year_is_no_tier_and_stands_alone() {
        let years = [2026, 2027].map(|year| badge("year", year, None));
        let last = &years[1];
        assert_eq!(level_name(last, Lang::English), None);
        assert_eq!(caption(last, Lang::English), "2027");
        assert_eq!(grouped(years.to_vec()).len(), 2);
    }

    #[test]
    fn one_and_many_are_said_apart() {
        let said = |tier| reason(&badge("finale", tier, None), Lang::English);
        assert_eq!(said(1), "A series finale within a day of airing");
        assert_eq!(said(3), "3 series finales within a day of airing");
    }

    #[test]
    fn the_badges_of_leaks_are_named_and_say_what_earns_them() {
        let said = |code, tier, lang| {
            let badge = badge(code, tier, None);
            (name(&badge, lang), caption(&badge, lang))
        };
        let traveller = said("time_traveller", 1, Lang::English);
        assert_eq!(traveller.0, "Time Traveller");
        assert_eq!(traveller.1, "An episode before its air date");
        let fresh = said("fresh_from_the_future", 5, Lang::Galician);
        assert_eq!(fresh.0, "Recén chegado do futuro");
        assert_eq!(
            fresh.1,
            "5 episodios nas 24 horas seguintes a saíren antes de tempo"
        );
    }

    /// Everybody sees the badges of a profile, and nothing public says that something leaked.
    #[test]
    fn the_badges_of_leaks_never_speak_of_a_leak() {
        let leaks = ["leak", "filtra", "vaza", "divulg", "likin", "likiĝ"];
        for lang in Lang::ALL {
            for (code, count) in [
                ("time_traveller", 1),
                ("time_traveller", 5),
                ("fresh_from_the_future", 1),
                ("fresh_from_the_future", 5),
            ] {
                let badge = badge(code, count, None);
                let said =
                    format!("{} {}", name(&badge, lang), reason(&badge, lang)).to_lowercase();
                assert!(leaks.iter().all(|leak| !said.contains(leak)), "{said}");
            }
        }
    }

    #[test]
    fn a_badge_newer_than_the_app_shows_its_code_in_words() {
        let unknown = badge("night_owl", 2, None);
        assert_eq!(name(&unknown, Lang::Galician), "Night owl");
        assert_eq!(reason(&unknown, Lang::English), "");
        assert_eq!(level_name(&unknown, Lang::English).as_deref(), Some("Wood"));
        let titled = badge("binge", 1, Some(7));
        assert_eq!(caption(&titled, Lang::English), "Winter Meridian");
    }

    #[test]
    fn complete_is_said_of_the_highest_level_alone() {
        let whole = |tier| Badge {
            is_complete: true,
            ..badge("on_air", tier, Some(7))
        };
        let group = grouped(vec![whole(4), whole(5)]).remove(0);
        let said = |lang| -> Vec<_> {
            let names = group.iter().map(|badge| level_name(badge, lang));
            names.map(Option::unwrap_or_default).collect()
        };
        assert_eq!(said(Lang::English), ["Silver complete", "Bronze"]);
        assert_eq!(said(Lang::Galician), ["Prata completa", "Bronce"]);
    }

    #[test]
    fn the_top_of_a_show_is_told_once_reached() {
        let of = |tier, top_tier| {
            let badge = Badge {
                top_tier,
                ..badge("on_air", tier, Some(7))
            };
            top_reached(&badge, Lang::English)
        };
        let bronze = "Bronze is the top level for this show";
        assert_eq!(of(4, Some(4)).as_deref(), Some(bronze));
        assert_eq!(of(3, Some(4)), None);
        assert_eq!(of(10, Some(11)), None, "the secret one stays one");
        assert_eq!(of(4, None), None);
    }

    #[test]
    fn a_binge_says_its_days_once_they_are_more_than_one() {
        let said = |tier, count, days| {
            let badge = Badge {
                count,
                days: Some(days),
                ..badge("binge", tier, Some(7))
            };
            reason(&badge, Lang::English)
        };
        assert_eq!(said(5, 13, 1), "13 episodes in 24 hours");
        assert_eq!(said(6, 21, 3), "21 episodes in 3 days");
        assert_eq!(said(10, 144, 21), "144 episodes in 21 days");
    }
}
