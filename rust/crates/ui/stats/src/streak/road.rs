/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 16:14:46.183312
+ Revised: 	2026/12/29 15:35:26.150748
*/

//! The milestones of the streak, and the three of them the card draws.

/// In days, those everybody may know of: `DAILY_STREAK` in the server's `badges/catalog.rs`.
const KNOWN: [i32; 10] = [3, 7, 14, 30, 60, 100, 200, 365, 730, 1095];
/// The last level, which is secret until it is earned. After it comes every whole year.
const LAST: i32 = 1825;
const YEAR: i32 = 365;
/// Where the three stand on the line, in hundredths of it. It goes on after the last.
pub const STOPS: [f64; 3] = [22.0, 62.0, 92.0];

/// The milestones that somebody with a run of `best` days may know of. Whoever has the last level sees two years past
/// their best.
fn milestones(best: i32) -> Vec<i32> {
    let mut all = KNOWN.to_vec();
    if best >= LAST {
        let years = LAST / YEAR..=best / YEAR + 2;
        all.extend(years.map(|year| year.saturating_mul(YEAR)));
    }
    all
}

/// The part of the way that is near.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Road {
    /// Three milestones: the first ones, later the last one reached and the two after it, and in the end the last ones.
    pub near: [i32; 3],
    /// The next badge, while there is one to know of.
    pub next: Option<i32>,
    /// How much of the line is done, in hundredths.
    pub done: f64,
}

impl Road {
    /// With `current` days in a row and every milestone up to `best` behind.
    pub fn of(current: i32, best: i32) -> Self {
        let milestones = milestones(best);
        let next_at = milestones.partition_point(|days| *days <= best);
        let from = if next_at < STOPS.len() {
            0
        } else {
            (next_at - 1).min(milestones.len() - STOPS.len())
        };
        let near = [0, 1, 2].map(|place| milestones[from + place]);
        Self {
            near,
            next: milestones.get(next_at).copied(),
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
        assert_eq!([0, 6, 7].map(|days| next(days, days)), [3, 7, 14].map(Some));
        assert_eq!(next(11, 34), Some(60), "the 30-day badge is there already");
        assert_eq!(
            [100, 365, 800, 1825, 2200].map(|days| next(days, days)),
            [200, 730, 1095, 2190, 2555].map(Some)
        );
    }

    #[test]
    fn nothing_tells_of_the_last_level_before_it_is_earned() {
        for best in [365, 730, 1095, 1500, 1824] {
            let road = Road::of(best, best);
            assert_eq!(road.near, [365, 730, 1095], "{best}");
            assert_eq!(
                road.next,
                (best < 1095).then_some(if best < 730 { 730 } else { 1095 })
            );
        }
        assert!((Road::of(1500, 1500).done - 92.0).abs() < 1e-9);
        assert_eq!(Road::of(3, 1825).near, [1825, 2190, 2555]);
    }

    #[test]
    fn the_road_shows_the_first_ones_and_later_the_last_one_reached() {
        let near = |best| Road::of(0, best).near;
        assert_eq!(near(0), [3, 7, 14]);
        assert_eq!(near(13), [3, 7, 14]);
        assert_eq!(near(14), [14, 30, 60]);
        assert_eq!(near(2200), [2190, 2555, 2920]);
    }

    #[test]
    fn the_line_reaches_a_milestone_on_its_day() {
        let done = |current| Road::of(current, current).done;
        assert!(done(0).abs() < 1e-9);
        assert!((done(3) - 22.0).abs() < 1e-9);
        assert!((done(7) - 62.0).abs() < 1e-9);
        assert!(done(5) > 22.0 && done(5) < 62.0);
        assert!((done(14) - 22.0).abs() < 1e-9, "a new stretch begins");
    }
}
