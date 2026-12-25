/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:36.853240
+ Revised: 	2026/12/25 02:50:36.853240
*/

//! What each badge is called, its tier and why it was earned, and one place on the shelf for each however many of its
//! tiers somebody has.

use renar_model_api::{Badge, BadgeTitle, MyBadge, Streak};
use renar_model_i18n::{Lang, fill};

/// Its tiers are days in a row.
const STREAK: &str = "daily_streak";

/// `mine` as everybody sees it.
pub fn public(mine: MyBadge) -> Badge {
    Badge {
        id: mine.id,
        code: mine.code,
        tier: mine.tier,
        count: mine.count,
        earned_at: mine.earned_at,
        title: mine.title,
    }
}

/// What it is called. One newer than this version shows its code in words, never a blank.
pub fn name(badge: &Badge, lang: Lang) -> String {
    let known = match badge.code.as_str() {
        "on_air" => "On air",
        "binge" => "Binge",
        "premiere_night" => "Premiere night",
        "finale" => "Finale",
        STREAK => "Daily streak",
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

/// The tier its ring shows; `None` for a streak.
pub fn tier_of(badge: &Badge) -> Option<i32> {
    (badge.code != STREAK).then_some(badge.tier)
}

/// Bronze, silver or gold; `None` for a badge without tiers.
pub fn tier_name(badge: &Badge, lang: Lang) -> Option<String> {
    let name = match tier_of(badge)? {
        1 => "Bronze",
        2 => "Silver",
        3 => "Gold",
        _ => return None,
    };
    Some(lang.tr(name).to_owned())
}

/// The sentence for one, and for more.
fn sentences(code: &str) -> Option<[&'static str; 2]> {
    Some(match code {
        "on_air" => [
            "An episode within a day of airing",
            "{n} episodes within a day of airing",
        ],
        "binge" => ["An episode in 24 hours", "{n} episodes in 24 hours"],
        "premiere_night" => [
            "A season premiere within a day of airing",
            "Season premieres of {n} shows within a day of airing",
        ],
        "finale" => [
            "A series finale within a day of airing",
            "{n} series finales within a day of airing",
        ],
        STREAK => ["{n} day in a row", "{n} days in a row"],
        _ => return None,
    })
}

/// Why it was earned; empty for one this version doesn't know.
pub fn reason(badge: &Badge, lang: Lang) -> String {
    let Some([one, more]) = sentences(&badge.code) else {
        return String::new();
    };
    let text = if badge.count == 1 { one } else { more };
    fill(lang.tr(text), &[("n", &badge.count.to_string())])
}

/// The title it was earned with, if it is about one.
pub fn about(badge: &Badge) -> Option<&str> {
    let title: Option<&BadgeTitle> = badge.title.as_ref();
    title.map(|title| title.title.as_str())
}

/// The line under its name on the shelf: the title, or how much it took.
pub fn caption(badge: &Badge, lang: Lang) -> String {
    about(badge).map_or_else(|| reason(badge, lang), str::to_owned)
}

/// "Daily streak: 3 days · longest 12".
pub fn streak_line(streak: &Streak, lang: Lang) -> String {
    let days = if streak.current == 1 {
        "{n} day"
    } else {
        "{n} days"
    };
    let days = fill(lang.tr(days), &[("n", &streak.current.to_string())]);
    fill(
        lang.tr("Daily streak: {days} · longest {longest}"),
        &[("days", &days), ("longest", &streak.longest.to_string())],
    )
}

/// The badges as the shelf shows them, in the server's order: the tiers of one badge about one title together, the highest
/// first. Every milestone of the streak stands on its own.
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
    }
    groups
}

#[cfg(test)]
mod tests {
    use renar_model_api::{Badge, Streak};
    use renar_model_i18n::Lang;

    use super::{caption, grouped, name, reason, streak_line, tier_name};

    fn badge(code: &str, tier: i32, title: Option<i64>) -> Badge {
        serde_json::from_value(serde_json::json!({
            "id": 1, "code": code, "tier": tier, "count": tier, "earned_at": "2026-12-24T20:00:00Z",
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
        assert_eq!(tier_name(&groups[0][0], Lang::English), None);
    }

    #[test]
    fn one_and_many_are_said_apart() {
        let said = |tier| reason(&badge("finale", tier, None), Lang::English);
        assert_eq!(said(1), "A series finale within a day of airing");
        assert_eq!(said(3), "3 series finales within a day of airing");
        let days = |current| Streak {
            current,
            longest: 12,
        };
        let line = |current| streak_line(&days(current), Lang::English);
        assert_eq!(line(1), "Daily streak: 1 day · longest 12");
        assert_eq!(line(3), "Daily streak: 3 days · longest 12");
    }

    #[test]
    fn a_badge_newer_than_the_app_shows_its_code_in_words() {
        let unknown = badge("night_owl", 2, None);
        assert_eq!(name(&unknown, Lang::Galician), "Night owl");
        assert_eq!(reason(&unknown, Lang::English), "");
        assert_eq!(
            tier_name(&unknown, Lang::English).as_deref(),
            Some("Silver")
        );
        let titled = badge("binge", 1, Some(7));
        assert_eq!(caption(&titled, Lang::English), "Winter Meridian");
    }
}
