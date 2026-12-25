/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:39.381311
+ Revised: 	2026/12/25 02:50:39.381311
*/

//! Days as the reader's own clock counts them.

use jiff::civil::Date;
use jiff::tz::{Offset, TimeZone};
use jiff::{Timestamp, ZonedDateTime};

/// The day `at` was, on the clock it was noted on (`offset`, minutes east of UTC) or on this device's.
#[must_use]
pub fn day_of(at: Timestamp, offset: Option<i32>) -> Date {
    let own = offset.and_then(|minutes| Offset::from_seconds(minutes * 60).ok());
    let zone = own.map_or_else(TimeZone::system, TimeZone::fixed);
    at.to_zoned_datetime(zone).date()
}

/// Minutes east of UTC on this device's clock: now, or at the midnight that opens `day`, since the clocks change in
/// between. `None` when the device can't tell, and the server then counts in UTC.
pub fn minutes_east(day: Option<Date>) -> Option<i32> {
    let zone = TimeZone::try_system()
        .inspect_err(|error| tracing::warn!(%error, "this device can't tell its time zone"))
        .ok()?;
    minutes_east_in(zone, day)
}

fn minutes_east_in(zone: TimeZone, day: Option<Date>) -> Option<i32> {
    let moment = match day {
        None => ZonedDateTime::now().with_time_zone(zone),
        Some(day) => day.to_zoned_datetime(zone).ok()?,
    };
    Some(moment.offset().seconds() / 60)
}

#[cfg(test)]
mod tests {
    use jiff::Timestamp;
    use jiff::civil::date;
    use jiff::tz::TimeZone;

    use super::{day_of, minutes_east_in};

    #[test]
    fn a_watch_belongs_to_the_day_of_the_clock_it_was_noted_on() {
        let late: Timestamp = "2026-01-05T22:40:00Z".parse().expect("a moment");
        assert_eq!(day_of(late, Some(120)), date(2026, 1, 6));
        assert_eq!(day_of(late, Some(0)), date(2026, 1, 5));
        assert_eq!(day_of(late, Some(-23 * 60)), date(2026, 1, 4));
    }

    #[test]
    fn the_clock_is_the_one_of_that_day() {
        // the rule itself, so the test needs no table of time zones
        let madrid = TimeZone::posix("CET-1CEST,M3.5.0,M10.5.0/3").expect("a rule");
        let minutes = |day| minutes_east_in(madrid.clone(), Some(day));
        assert_eq!(minutes(date(2026, 1, 5)), Some(60));
        assert_eq!(minutes(date(2026, 7, 5)), Some(120));
        assert_eq!(minutes(date(2026, 10, 25)), Some(120), "before the change");
        assert_eq!(minutes(date(2026, 10, 26)), Some(60), "after it");
    }
}
