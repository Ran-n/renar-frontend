/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:34.786753
+ Revised: 	2026/12/25 02:50:34.786753
*/

//! How the profile says a time.

use renar_model_i18n::Lang;

const HOUR: i32 = 60;
const DAY: i32 = 24 * HOUR;
const MONTH: i32 = 30 * DAY;
const YEAR: i32 = 365 * DAY;

/// "1mo 4d 3h": the three largest parts of `minutes` that aren't zero.
#[must_use]
pub fn watch_time(minutes: i32, lang: Lang) -> String {
    let minutes = minutes.max(0);
    let parts = [
        (minutes / YEAR, lang.tr("y")),
        (minutes % YEAR / MONTH, lang.tr("mo")),
        (minutes % YEAR % MONTH / DAY, lang.tr("d")),
        (minutes % YEAR % MONTH % DAY / HOUR, lang.tr("h")),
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

#[cfg(test)]
mod tests {
    use renar_model_i18n::Lang;

    use super::watch_time;

    #[test]
    fn a_long_time_keeps_its_three_largest_parts() {
        let time = |minutes| watch_time(minutes, Lang::English);
        assert_eq!(time(0), "0m");
        assert_eq!(time(61), "1h 1m");
        assert_eq!(time(24 * 60), "1d");
        assert_eq!(time(365 * 24 * 60 + 31 * 24 * 60 + 61), "1y 1mo 1d");
    }
}
