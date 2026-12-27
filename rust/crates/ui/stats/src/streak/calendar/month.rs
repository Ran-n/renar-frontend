/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 16:14:46.124667
+ Revised: 	2026/12/27 17:12:55.469841
*/

//! A month as weeks from Monday, and how strongly each of its days is shaded.

use jiff::civil::Date;
use jiff::{Span, ToSpan};
use renar_model_api::{StreakDay, StreakHistory};

/// A month, by its first day.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub struct Month(Date);

impl Month {
    /// The one `day` is in.
    pub fn of(day: Date) -> Self {
        Self(day.first_of_month())
    }

    pub fn first(self) -> Date {
        self.0
    }

    pub fn last(self) -> Date {
        self.0.last_of_month()
    }

    pub fn days(self) -> impl Iterator<Item = Date> {
        self.0
            .series(1.day())
            .take_while(move |day| *day <= self.last())
    }

    /// The empty places before its first day.
    pub fn blanks(self) -> i8 {
        self.0.weekday().to_monday_zero_offset()
    }

    fn moved(self, by: Span) -> Option<Self> {
        self.0.checked_add(by).ok().map(Self)
    }

    /// The month before, while there is history left.
    pub fn earlier(self, history: &StreakHistory) -> Option<Self> {
        self.moved(-1.month()).filter(|_| history.earlier)
    }

    /// The month after, up to today's.
    pub fn later(self, today: Date) -> Option<Self> {
        self.moved(1.month())
            .filter(|month| *month <= Self::of(today))
    }
}

/// How strong a day's colour is, from 1 to 4; one without anything has 0. A day that counts with nothing in the diary has the
/// lightest: something was only begun, or repeated.
pub const fn strength(day: StreakDay) -> u8 {
    match day.watched {
        0 | 1 => 1,
        2 | 3 => 2,
        4..=6 => 3,
        _ => 4,
    }
}

#[cfg(test)]
mod tests {
    use jiff::civil::date;
    use renar_model_api::{StreakDay, StreakHistory};

    use super::{Month, strength};

    #[test]
    fn a_month_has_all_its_days_after_the_blanks_of_its_first_week() {
        let february = Month::of(date(2028, 2, 17));
        assert_eq!(february.days().count(), 29);
        assert_eq!(february.blanks(), 1, "a Tuesday");
        assert_eq!(Month::of(date(2026, 6, 1)).blanks(), 0, "a Monday");
        assert_eq!(Month::of(date(2026, 11, 1)).blanks(), 6, "a Sunday");
    }

    #[test]
    fn it_goes_back_while_there_is_more_and_forward_to_today() {
        let january = Month::of(date(2026, 1, 31));
        let december = Some(Month::of(date(2025, 12, 1)));
        let mut history = StreakHistory::default();
        assert_eq!(january.earlier(&history), None);
        history.earlier = true;
        assert_eq!(january.earlier(&history), december);
        let february = Some(Month::of(date(2026, 2, 1)));
        assert_eq!(january.later(date(2026, 2, 1)), february);
        assert_eq!(january.later(date(2026, 1, 31)), None);
    }

    #[test]
    fn more_is_stronger_and_a_day_that_counts_is_never_blank() {
        let shade = |watched| {
            strength(StreakDay {
                day: date(2026, 1, 1),
                watched,
                counts: true,
            })
        };
        assert_eq!([0, 1, 3, 6, 7, 200].map(shade), [1, 1, 2, 3, 4, 4]);
    }
}
