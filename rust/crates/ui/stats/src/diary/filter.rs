/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:42.226833
+ Revised: 	2026/12/27 23:47:04.689703
*/

//! What the diary is narrowed to, and keeping it on this device for each account.

use dioxus::prelude::*;
use jiff::civil::{Date, date};
use renar_model_api::DiaryKind;
use renar_platform_api::DiaryFilter;
use renar_platform_settings::Settings;

use crate::clock::minutes_east;
use crate::pieces::own_key;

/// The Flet app's keys; the reader's id follows each. Nothing picked is kept as an empty text.
const KIND: &str = "renar.diary.filter_type";
const SINCE: &str = "renar.diary.filter_from";
const UNTIL: &str = "renar.diary.filter_to";
/// Nothing was watched before there were films.
pub const FIRST_DAY: Date = date(1900, 1, 1);

/// Which watches are listed.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct Filter {
    pub kind: Option<DiaryKind>,
    /// From this day on.
    pub since: Option<Date>,
    /// Up to this day, itself too.
    pub until: Option<Date>,
}

impl Filter {
    /// Everything on `day`.
    pub fn only(day: Date) -> Self {
        Self {
            since: Some(day),
            until: Some(day),
            ..Self::default()
        }
    }

    /// With another first day. A last day before it moves to it, so the days stay the right way round.
    pub fn starting(self, since: Option<Date>) -> Self {
        let until = self
            .until
            .map(|until| since.map_or(until, |since| until.max(since)));
        Self {
            since,
            until,
            ..self
        }
    }

    /// With another last day. A first day after it moves to it.
    pub fn ending(self, until: Option<Date>) -> Self {
        let since = self
            .since
            .map(|since| until.map_or(since, |until| since.min(until)));
        Self {
            since,
            until,
            ..self
        }
    }

    /// What the server is asked. It cuts the days at this device's midnights, as the headings do; a bound that isn't set
    /// goes with the clock of now.
    pub fn asked(self) -> DiaryFilter {
        let closing = self.until.and_then(|day| day.tomorrow().ok());
        DiaryFilter {
            kind: self.kind,
            since: self.since,
            until: self.until,
            offset: minutes_east(self.since),
            offset_until: minutes_east(closing),
        }
    }
}

/// Whether `text`, from a picker's field, is a day whose year is still being typed: the field gives "0020-01-05" on the way
/// to 2026.
pub fn is_half_typed(text: &str) -> bool {
    text.parse::<Date>().is_ok_and(|day| day.year() < 1000)
}

/// A day a picker gave: one outside what can be picked becomes the nearest that can.
pub fn picked(text: &str, today: Date) -> Option<Date> {
    let day: Date = text.parse().ok()?;
    Some(day.clamp(FIRST_DAY, today.max(FIRST_DAY)))
}

/// The filter this account left on this device.
pub fn restore() -> Filter {
    let settings = consume_context::<Settings>();
    let saved = |key| {
        let text = settings.get::<String>(&own_key(key));
        text.filter(|text| !text.is_empty())
    };
    let day = |key| {
        let day = saved(key)?.parse::<Date>();
        day.inspect_err(|_| tracing::warn!("a day kept for the diary's filter isn't one"))
            .ok()
    };
    let kind = saved(KIND);
    Filter {
        kind: DiaryKind::ALL
            .into_iter()
            .find(|known| Some(known.wire()) == kind.as_deref()),
        since: day(SINCE),
        until: day(UNTIL),
    }
}

/// Keeps `filter` for the next time.
pub fn save(filter: &Filter) {
    let settings = consume_context::<Settings>();
    let day = |day: Option<Date>| day.map(|day| day.to_string()).unwrap_or_default();
    settings.set(&own_key(KIND), &filter.kind.map_or("", DiaryKind::wire));
    settings.set(&own_key(SINCE), &day(filter.since));
    settings.set(&own_key(UNTIL), &day(filter.until));
}

#[cfg(test)]
mod tests {
    use jiff::civil::{Date, date};

    use super::{FIRST_DAY, Filter, is_half_typed, picked};

    fn between(since: Date, until: Date) -> Filter {
        Filter {
            since: Some(since),
            until: Some(until),
            ..Filter::default()
        }
    }

    #[test]
    fn the_days_stay_the_right_way_round() {
        let (early, middle, late) = (date(2026, 1, 5), date(2026, 2, 5), date(2026, 3, 5));
        assert_eq!(
            between(early, middle).starting(Some(late)),
            between(late, late)
        );
        assert_eq!(
            between(middle, late).ending(Some(early)),
            between(early, early)
        );
        assert_eq!(
            between(early, late).starting(Some(middle)),
            between(middle, late)
        );
        assert_eq!(Filter::default().ending(Some(late)).since, None);
        assert_eq!(between(early, late).starting(None).until, Some(late));
    }

    #[test]
    fn a_year_is_waited_for_until_it_is_whole() {
        for typed in ["0002-01-05", "0020-01-05", "0202-01-05"] {
            assert!(is_half_typed(typed), "{typed}");
        }
        assert!(!is_half_typed("2026-01-05"));
        assert!(!is_half_typed(""), "the field was emptied");
    }

    #[test]
    fn only_a_day_from_the_first_film_to_today_is_picked() {
        let today = date(2026, 1, 5);
        assert_eq!(picked("2025-12-31", today), Some(date(2025, 12, 31)));
        assert_eq!(picked("2026-01-06", today), Some(today));
        assert_eq!(picked("1890-01-06", today), Some(FIRST_DAY));
        assert_eq!(picked("", today), None);
    }
}
