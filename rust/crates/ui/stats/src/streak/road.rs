/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 16:14:46.183312
+ Revised: 	2026/12/27 17:12:55.319900
*/

//! The milestones of the streak, and the three of them the card draws.

/// The first ones in days, then every whole year: `STREAK_MILESTONES` in the server's `badges/catalog.rs`.
const FIRST: [i32; 3] = [7, 30, 100];
const YEAR: i32 = 365;
/// Where the three stand on the line, in hundredths of it. It goes on after the last.
pub const STOPS: [f64; 3] = [22.0, 62.0, 92.0];

fn milestones() -> impl Iterator<Item = i32> {
    let years = (1..).map(|year: i32| year.saturating_mul(YEAR));
    FIRST.into_iter().chain(years)
}

/// The part of the way that is near.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Road {
    /// Three milestones: the first ones, or later the last one reached and the two after it.
    pub near: [i32; 3],
    /// The next badge.
    pub next: i32,
    /// How much of the line is done, in hundredths.
    pub done: f64,
}

impl Road {
    /// With `current` days in a row and every milestone up to `best` behind.
    pub fn of(current: i32, best: i32) -> Self {
        let next_at = milestones().take_while(|days| *days <= best).count();
        let from = if next_at < FIRST.len() {
            0
        } else {
            next_at - 1
        };
        let mut ahead = milestones().skip(from);
        let near = [(); 3].map(|()| ahead.next().unwrap_or(i32::MAX));
        Self {
            near,
            next: near[next_at - from],
            done: done(current, near),
        }
    }
}

/// Between two milestones the line goes by days, so each stretch has a scale of its own.
fn done(current: i32, near: [i32; 3]) -> f64 {
    let (mut day, mut stop) = (0, 0.0);
    for (next_day, next_stop) in near.into_iter().zip(STOPS) {
        if current < next_day {
            let share = f64::from(current - day) / f64::from(next_day - day);
            return stop + share * (next_stop - stop);
        }
        (day, stop) = (next_day, next_stop);
    }
    stop
}

#[cfg(test)]
mod tests {
    use super::Road;

    #[test]
    fn the_next_badge_is_one_never_earned() {
        let next = |current, best| Road::of(current, best).next;
        assert_eq!([0, 6, 7].map(|days| next(days, days)), [7, 7, 30]);
        assert_eq!(next(11, 34), 100, "the 30-day badge is there already");
        assert_eq!(
            [100, 365, 800].map(|days| next(days, days)),
            [365, 730, 1095]
        );
    }

    #[test]
    fn the_road_shows_the_first_ones_and_later_the_last_one_reached() {
        let near = |best| Road::of(0, best).near;
        assert_eq!(near(0), [7, 30, 100]);
        assert_eq!(near(99), [7, 30, 100]);
        assert_eq!(near(120), [100, 365, 730]);
        assert_eq!(near(800), [730, 1095, 1460]);
    }

    #[test]
    fn the_line_reaches_a_milestone_on_its_day() {
        let done = |current| Road::of(current, current).done;
        assert!(done(0).abs() < 1e-9);
        assert!((done(7) - 22.0).abs() < 1e-9);
        assert!((done(30) - 62.0).abs() < 1e-9);
        assert!(done(11) > 22.0 && done(11) < 62.0);
        assert!((done(100) - 22.0).abs() < 1e-9, "a new stretch begins");
    }
}
