/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.805371
+ Revised: 	2026/12/27 16:14:54.000909
*/

//! Days and moments as the reader is shown them.

use jiff::civil::Date;
use jiff::tz::{Offset, TimeZone};
use jiff::{Timestamp, ZonedDateTime};
use renar_model_i18n::fill;
use renar_ui_shared::Words;

/// Each is a text to translate.
const MONTHS: [&str; 12] = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
];

/// When a watch happened, and the clock it was noted on.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Moment {
    /// The instant.
    pub at: Timestamp,
    /// That clock, in minutes east of UTC; `None` when it isn't known.
    pub offset: Option<i32>,
}

impl Moment {
    /// The moment on its own clock, or on this device's when that isn't known.
    pub(crate) fn local(self) -> ZonedDateTime {
        let own = self
            .offset
            .and_then(|minutes| Offset::from_seconds(minutes * 60).ok());
        let zone = own.map_or_else(TimeZone::system, TimeZone::fixed);
        self.at.to_zoned_datetime(zone)
    }
}

/// Today, on this device's clock.
#[must_use]
pub fn today() -> Date {
    ZonedDateTime::now().date()
}

/// "05 Jan 2010", in the reader's language and its order.
#[must_use]
pub fn day_text(day: Date, words: Words) -> String {
    let month = usize::try_from(day.month() - 1).unwrap_or_default();
    let (number, year) = (format!("{:02}", day.day()), day.year().to_string());
    let values = [
        ("day", number.as_str()),
        ("month", words.tr(MONTHS[month])),
        ("year", year.as_str()),
    ];
    fill(words.tr("{day} {month} {year}"), &values)
}

/// "Jan 2010", in the reader's language, for the month `day` is in.
#[must_use]
pub fn month_text(day: Date, words: Words) -> String {
    let month = usize::try_from(day.month() - 1).unwrap_or_default();
    format!("{} {}", words.tr(MONTHS[month]), day.year())
}

/// "05 Jan 2010 14:30", on the moment's own clock.
#[must_use]
pub fn moment_text(moment: Moment, words: Words) -> String {
    let local = moment.local();
    format!(
        "{} {:02}:{:02}",
        day_text(local.date(), words),
        local.hour(),
        local.minute()
    )
}

/// A catalog's day ("2010-01-05") as [`day_text`]; one that can't be read stays as it is.
#[must_use]
pub fn air_text(day: &str, words: Words) -> String {
    day.parse()
        .map_or_else(|_| day.to_owned(), |day| day_text(day, words))
}

/// Whether a catalog's day is still to come. One nobody has set yet isn't: there is nothing to wait for.
#[must_use]
pub fn is_future(day: Option<&str>) -> bool {
    day.and_then(|day| day.parse::<Date>().ok())
        .is_some_and(|day| day > today())
}

#[cfg(test)]
mod tests {
    use jiff::Timestamp;

    use super::{Moment, is_future};

    #[test]
    fn a_moment_is_read_on_the_clock_it_was_noted_on() {
        let at: Timestamp = "2026-01-05T22:40:00Z".parse().expect("a moment");
        let local = Moment {
            at,
            offset: Some(120),
        }
        .local();
        assert_eq!((local.day(), local.hour(), local.minute()), (6, 0, 40));
    }

    #[test]
    fn only_a_known_day_after_today_is_to_come() {
        assert!(is_future(Some("9000-01-01")));
        assert!(!is_future(Some("1999-01-01")));
        assert!(!is_future(Some("")));
        assert!(!is_future(None));
    }
}
