/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:30.445257
+ Revised: 	2026/12/28 06:59:46.943148
*/

//! Days and moments in the reader's language.

use jiff::civil::Date;
use jiff::tz::{Offset, TimeZone};
use jiff::{Timestamp, ZonedDateTime};
use renar_model_i18n::{Lang, fill};

const MONTHS: [&str; 12] = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
];
/// Premium given for life ends in this year.
const FOREVER: i16 = 9999;

/// Today on this device.
#[must_use]
pub fn today() -> Date {
    ZonedDateTime::now().date()
}

fn month_name(day: Date, lang: Lang) -> &'static str {
    let month = usize::try_from(day.month() - 1).map_or("", |at| MONTHS[at]);
    lang.tr(month)
}

/// `Jan 2010`, the month `day` is in.
#[must_use]
pub fn month_text(day: Date, lang: Lang) -> String {
    format!("{} {}", month_name(day, lang), day.year())
}

/// `05 Jan 2010`, in the language's own order.
#[must_use]
pub fn day_text(day: Date, lang: Lang) -> String {
    let values = [
        ("day", &*format!("{:02}", day.day())),
        ("month", month_name(day, lang)),
        ("year", &*day.year().to_string()),
    ];
    fill(lang.tr("{day} {month} {year}"), &values)
}

/// `moment` on the clock it was noted on (`minutes_east` of UTC) when that is known, else on this device's.
#[must_use]
pub fn on_its_clock(moment: Timestamp, minutes_east: Option<i32>) -> ZonedDateTime {
    let offset = minutes_east.and_then(|minutes| Offset::from_seconds(minutes * 60).ok());
    moment.to_zoned_datetime(offset.map_or_else(TimeZone::system, TimeZone::fixed))
}

/// The day of `moment`, as [`on_its_clock`] tells it.
#[must_use]
pub fn moment_day(moment: Timestamp, minutes_east: Option<i32>, lang: Lang) -> String {
    day_text(on_its_clock(moment, minutes_east).date(), lang)
}

/// The day and the hour of `moment`: `05 Jan 2010 14:30`.
#[must_use]
pub fn moment_text(moment: Timestamp, minutes_east: Option<i32>, lang: Lang) -> String {
    let there = on_its_clock(moment, minutes_east);
    let day = day_text(there.date(), lang);
    format!("{day} {:02}:{:02}", there.hour(), there.minute())
}

/// Until when premium lasts: a day, or that it never ends.
#[must_use]
pub fn premium_end(until: Timestamp, lang: Lang) -> String {
    if until.to_zoned_datetime(TimeZone::UTC).year() >= FOREVER {
        return lang.tr("Yours for life").to_owned();
    }
    let date = moment_day(until, None, lang);
    fill(lang.tr("Active until {date}"), &[("date", &date)])
}

/// The catalog's `2010-01-05` as [`day_text`]; anything else as it came.
#[must_use]
pub fn air_date_text(air_date: &str, lang: Lang) -> String {
    let day = air_date.parse::<Date>();
    day.map_or_else(|_| air_date.to_owned(), |day| day_text(day, lang))
}

#[cfg(test)]
mod tests {
    use jiff::civil::date;

    use super::*;

    const EN: Lang = Lang::English;

    #[test]
    fn a_day_is_written_in_the_language() {
        let day = date(2010, 1, 5);
        assert_eq!(day_text(day, EN), "05 Jan 2010");
        assert_eq!(month_text(day, EN), "Jan 2010");
        for lang in Lang::ALL {
            let text = day_text(day, lang);
            assert!(text.contains("2010") && !text.contains('{'), "{text}");
        }
        assert_eq!(air_date_text("2010-12-31", EN), "31 Dec 2010");
        assert_eq!(air_date_text("soon", EN), "soon");
    }

    #[test]
    fn a_moment_is_read_on_the_clock_it_was_noted_on() {
        let moment: Timestamp = "2026-12-24T23:30:00Z".parse().expect("a moment");
        assert_eq!(moment_text(moment, Some(120), EN), "25 Dec 2026 01:30");
        assert_eq!(moment_day(moment, Some(-60), EN), "24 Dec 2026");
    }

    #[test]
    fn premium_for_life_never_ends() {
        let end = |text: &str| premium_end(text.parse().expect("a moment"), EN);
        assert_eq!(end("9999-01-01T00:00:00Z"), "Yours for life");
        assert_eq!(end("2027-03-04T12:00:00Z"), "Active until 04 Mar 2027");
    }
}
