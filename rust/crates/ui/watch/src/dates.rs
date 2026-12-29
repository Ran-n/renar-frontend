/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.805371
+ Revised: 	2026/12/29 18:00:35.735329
*/

//! Days and moments as the reader is shown them, in Home's words.

use jiff::civil::Date;
use jiff::{Timestamp, ZonedDateTime};
use renar_model_api::Episode;
use renar_ui_home::wording::airing;
pub use renar_ui_home::wording::dates::today;
use renar_ui_home::wording::dates::{self, air_date_text, on_its_clock};
use renar_ui_shared::Words;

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
        on_its_clock(self.at, self.offset)
    }
}

/// "05 Jan 2010", in the reader's language and its order.
#[must_use]
pub fn day_text(day: Date, words: Words) -> String {
    dates::day_text(day, words.lang())
}

/// "Jan 2010", in the reader's language, for the month `day` is in.
#[must_use]
pub fn month_text(day: Date, words: Words) -> String {
    dates::month_text(day, words.lang())
}

/// "05 Jan 2010 14:30", on the moment's own clock.
#[must_use]
pub fn moment_text(moment: Moment, words: Words) -> String {
    dates::moment_text(moment.at, moment.offset, words.lang())
}

/// A catalog's day ("2010-01-05") as [`day_text`]; one that can't be read stays as it is.
#[must_use]
pub fn air_text(day: &str, words: Words) -> String {
    air_date_text(day, words.lang())
}

/// Whether a catalog's day is still to come. One nobody has set yet isn't: there is nothing to wait for.
#[must_use]
pub fn is_future(day: Option<&str>) -> bool {
    airing::is_future(day, today())
}

/// Whether `episode` isn't out yet for the reader, so it can't be marked. One that leaked is out: the server only tells of
/// it to an account that asked for leaks.
#[must_use]
pub fn is_to_come(episode: &Episode) -> bool {
    to_come_on(episode, today())
}

/// Whether `episode` is out only because it leaked. From its official day on it is an episode like any other.
#[must_use]
pub fn is_leaked(episode: &Episode) -> bool {
    leaked_on(episode, today())
}

fn to_come_on(episode: &Episode, today: Date) -> bool {
    episode.leaked_at.is_none() && airing::is_future(episode.air_date.as_deref(), today)
}

fn leaked_on(episode: &Episode, today: Date) -> bool {
    episode.leaked_at.is_some() && airing::is_future(episode.air_date.as_deref(), today)
}

#[cfg(test)]
mod tests {
    use jiff::Timestamp;

    use renar_model_api::Episode;

    use super::{Moment, is_future, is_leaked, is_to_come, leaked_on, to_come_on};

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

    #[test]
    fn a_leak_is_out_and_told_apart_until_its_official_day() {
        let of = |day: &str, leaked_at| {
            let episode = Episode {
                air_date: Some(day.to_owned()),
                leaked_at,
                ..Episode::default()
            };
            (is_to_come(&episode), is_leaked(&episode))
        };
        let leak = Some(Timestamp::UNIX_EPOCH);
        assert_eq!(of("9000-01-01", None), (true, false));
        assert_eq!(of("9000-01-01", leak), (false, true));
        assert_eq!(of("1999-01-01", leak), (false, false));
    }

    /// In New York it is still the evening before when the official day has begun in UTC.
    #[test]
    fn west_of_utc_a_leak_stays_open_and_labelled_on_the_evening_before() {
        let episode = Episode {
            air_date: Some("2027-01-05".to_owned()),
            leaked_at: Some(Timestamp::UNIX_EPOCH),
            ..Episode::default()
        };
        let seen = |at: &str| {
            let at = at.parse().expect("a moment");
            let offset = Some(-5 * 60);
            let today = Moment { at, offset }.local().date();
            (to_come_on(&episode, today), leaked_on(&episode, today))
        };
        assert_eq!(
            seen("2027-01-05T02:30:00Z"),
            (false, true),
            "21:30 on the 4th"
        );
        assert_eq!(
            seen("2027-01-05T05:30:00Z"),
            (false, false),
            "00:30 on the 5th"
        );
    }
}
