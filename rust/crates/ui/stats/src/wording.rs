/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:43.383058
+ Revised: 	2026/12/28 12:19:21.472685
*/

//! How a time and a place in the ranking are said.

use renar_model_i18n::{Lang, fill};

const HOUR: i32 = 60;
const DAY: i32 = 24 * HOUR;
const MONTH: i32 = 30 * DAY;
const YEAR: i32 = 365 * DAY;

/// "1mo 4d 3h": the three largest parts of `minutes` that aren't zero.
#[must_use]
pub fn watch_time(minutes: i32, lang: Lang) -> String {
    let minutes = minutes.max(0);
    let rest = minutes % YEAR;
    let months = (rest / MONTH).min(11); // the last days of a year are no twelfth month
    let rest = rest - months * MONTH;
    let parts = [
        (minutes / YEAR, lang.tr("y")),
        (months, lang.tr("mo")),
        (rest / DAY, lang.tr("d")),
        (rest % DAY / HOUR, lang.tr("h")),
        (minutes % HOUR, lang.tr("m")),
    ];
    let parts = parts.into_iter().filter(|(count, _)| *count > 0).take(3);
    let parts: Vec<_> = parts
        .map(|(count, unit)| format!("{count}{unit}"))
        .collect();
    if parts.is_empty() {
        return format!("0{}", lang.tr("m"));
    }
    parts.join(" ")
}

/// The place to show. The server counts confirmed readers only, so one who isn't can stand one past the last: they are
/// shown as the last.
pub fn shown_rank(rank: i32, total: i32) -> i32 {
    if total > 0 { rank.min(total) } else { rank }
}

/// "top 5.0%" in the upper half and "bottom 5.0%" in the lower one; `None` with nobody to compare with.
pub fn standing(rank: i32, total: i32, lang: Lang) -> Option<String> {
    if total <= 1 {
        return None;
    }
    let rank = shown_rank(rank, total);
    let share = |part: i32| lang.tenths(f64::from(part) / f64::from(total) * 100.0);
    let (text, share) = if i64::from(rank) * 2 <= i64::from(total) {
        ("top {pct}%", share(rank))
    } else {
        ("bottom {pct}%", share(total - rank + 1))
    };
    Some(fill(lang.tr(text), &[("pct", &share)]))
}

#[cfg(test)]
mod tests {
    use renar_model_i18n::Lang;

    use super::{shown_rank, standing, watch_time};

    #[test]
    fn a_long_time_keeps_its_three_largest_parts() {
        let time = |minutes| watch_time(minutes, Lang::English);
        assert_eq!(time(0), "0m");
        assert_eq!(time(61), "1h 1m");
        assert_eq!(time(24 * 60), "1d");
        assert_eq!(time(365 * 24 * 60 + 31 * 24 * 60 + 61), "1y 1mo 1d");
        assert_eq!(time(364 * 24 * 60), "11mo 34d");
        assert_eq!(time(365 * 24 * 60), "1y");
    }

    #[test]
    fn nobody_stands_past_the_last_place() {
        assert_eq!(shown_rank(101, 100), 100);
        assert_eq!(shown_rank(3, 100), 3);
        assert_eq!(shown_rank(1, 0), 1);
    }

    #[test]
    fn each_half_is_counted_from_its_own_end() {
        let said = |rank, total| standing(rank, total, Lang::English);
        assert_eq!(said(5, 100).as_deref(), Some("top 5.0%"));
        assert_eq!(said(50, 100).as_deref(), Some("top 50.0%"));
        assert_eq!(said(51, 100).as_deref(), Some("bottom 50.0%"));
        assert_eq!(said(101, 100).as_deref(), Some("bottom 1.0%"));
        assert_eq!(said(1, 1), None);
    }

    #[test]
    fn only_english_has_a_point_before_the_decimals() {
        for lang in Lang::ALL {
            let said = standing(5, 200, lang).expect("not alone");
            let number = if lang == Lang::English { "2.5" } else { "2,5" };
            assert!(said.contains(number), "{said}");
        }
    }
}
