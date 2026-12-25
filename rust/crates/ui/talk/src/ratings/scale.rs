/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.518988
+ Revised: 	2026/12/25 02:50:44.518988
*/

//! The sums of a rating, 1 to 100: where it is on the half circle, what a typed one means, and how the outside scores
//! add up.

use std::f64::consts::PI;

use renar_model_api::Ratings;

/// A half circle inside a drawing, its flat side down: 0 at its left end, 100 at its right one.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Arc {
    /// The middle of its flat side.
    pub middle: (f64, f64),
    /// Its radius.
    pub radius: f64,
}

impl Arc {
    /// Where `value` is.
    pub fn point(self, value: i32) -> (f64, f64) {
        let angle = PI * (1.0 - f64::from(value) / 100.0);
        let (x, y) = self.middle;
        (x + self.radius * angle.cos(), y - self.radius * angle.sin())
    }

    /// The line from its left end to `value`, as an SVG path.
    pub fn path(self, value: i32) -> String {
        let ((from_x, from_y), (to_x, to_y), radius) =
            (self.point(0), self.point(value), self.radius);
        format!("M{from_x:.2} {from_y:.2}A{radius} {radius} 0 0 1 {to_x:.2} {to_y:.2}")
    }

    /// The rating a finger at `at` means, 1 to 100. Under the flat side it is the nearer end.
    pub fn value_at(self, at: (f64, f64)) -> i32 {
        let (right, up) = (at.0 - self.middle.0, self.middle.1 - at.1);
        if up < 0.0 {
            return if right >= 0.0 { 100 } else { 1 };
        }
        let angle = up.atan2(right).clamp(0.0, PI);
        whole((1.0 - angle / PI) * 100.0).clamp(1, 100)
    }
}

/// `value` as a whole number, a half going to the even one.
#[expect(
    clippy::cast_possible_truncation,
    reason = "a score is far below the limit"
)]
fn whole(value: f64) -> i32 {
    value.round_ties_even() as i32
}

/// A rating as it is shown. One outside 1 to 100 can only come from a damaged import.
pub const fn shown(rating: i32) -> i32 {
    match rating {
        ..1 => 1,
        1..=100 => rating,
        _ => 100,
    }
}

/// The rating a typed text stands for, put into 1 to 100; `None` when it is no number.
pub fn typed(text: &str) -> Option<i32> {
    let digits = text.trim();
    let is_number = !digits.is_empty() && digits.bytes().all(|byte| byte.is_ascii_digit());
    // more digits than fit are still a number, and above the highest
    is_number.then(|| digits.parse().map_or(100, shown))
}

/// What others give something: Renar's readers, and TMDB's.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct Scores {
    /// Renar's average and how many gave a rating.
    pub renar: Option<(i32, i32)>,
    /// TMDB's average and its votes.
    pub tmdb: Option<(i32, i32)>,
}

impl Scores {
    /// The two answers together; an average of 0 is none.
    pub fn new(renar: &Ratings, tmdb: Option<(i32, i32)>) -> Self {
        Self {
            renar: renar
                .average
                .filter(|&average| average != 0)
                .map(|average| (average, renar.count)),
            tmdb: tmdb.filter(|&(average, _)| average != 0),
        }
    }

    /// Both as one, each weighing what its votes do, so thousands aren't matched by a handful. `None` with only one.
    pub fn overall(self) -> Option<i32> {
        let ((renar, few), (tmdb, many)) = (self.renar?, self.tmdb?);
        let [renar, few, tmdb, many] = [renar, few, tmdb, many].map(f64::from);
        let votes = few + many;
        Some(whole(if votes > 0.0 {
            (renar * few + tmdb * many) / votes
        } else {
            f64::midpoint(renar, tmdb)
        }))
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::Ratings;

    use super::{Arc, Scores, shown, typed};

    const ARC: Arc = Arc {
        middle: (150.0, 128.0),
        radius: 110.0,
    };

    #[test]
    fn a_finger_on_a_rating_s_place_gives_that_rating() {
        for value in 1..=100 {
            assert_eq!(ARC.value_at(ARC.point(value)), value);
        }
    }

    #[test]
    fn a_finger_under_the_half_circle_gives_the_nearer_end() {
        assert_eq!(ARC.value_at((10.0, 140.0)), 1);
        assert_eq!(ARC.value_at((290.0, 140.0)), 100);
        assert_eq!(ARC.value_at((0.0, 128.0)), 1);
    }

    #[test]
    fn the_line_goes_from_the_left_end_to_the_rating() {
        assert_eq!(ARC.path(50), "M40.00 128.00A110 110 0 0 1 150.00 18.00");
    }

    #[test]
    fn a_typed_number_is_put_into_the_scale_and_nothing_else_is_one() {
        assert_eq!(typed(" 72 "), Some(72));
        assert_eq!(
            [typed("0"), typed("250"), typed("99999999999")],
            [Some(1), Some(100), Some(100)]
        );
        for wrong in ["", " ", "-5", "7.5", "\u{b2}", "ten"] {
            assert_eq!(typed(wrong), None, "{wrong}");
        }
        assert_eq!([shown(-3), shown(40), shown(400)], [1, 40, 100]);
    }

    #[test]
    fn the_overall_score_weighs_the_votes_and_needs_both() {
        let renar = |average, count| Ratings { average, count };
        let both = |few, many| Scores::new(&renar(Some(90), few), Some((70, many)));
        assert_eq!(both(1, 3).overall(), Some(75));
        assert_eq!(both(0, 0).overall(), Some(80));
        assert_eq!(Scores::new(&renar(None, 0), Some((70, 5))).overall(), None);
        assert_eq!(Scores::new(&renar(Some(0), 1), None), Scores::default());
    }
}
