/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 05:51:10.556360
+ Revised: 	2026/12/28 05:51:10.556360
*/

//! How far down a long list the reader is. Loading it again needs only what they have come to: the rest follows as they
//! scroll, as it did the first time.

use dioxus::prelude::*;

/// How many of `rows` rows end above `bottom` of a page `height` high, if they were all as high as each other.
fn above(rows: usize, bottom: f64, height: f64) -> usize {
    let share = if height > 0.0 { bottom / height } else { 1.0 };
    let all = f64::from(u32::try_from(rows).unwrap_or(u32::MAX));
    #[expect(
        clippy::cast_possible_truncation,
        clippy::cast_sign_loss,
        reason = "between none and all of them"
    )]
    let seen = (all * share.clamp(0.0, 1.0)).ceil() as usize;
    seen.min(rows)
}

/// How many of a list's `rows` rows are on screen or above it after it was scrolled, about.
#[must_use]
pub fn rows_seen(rows: usize, scrolled: &Event<ScrollData>) -> usize {
    let bottom = scrolled.scroll_top() + f64::from(scrolled.client_height());
    above(rows, bottom, f64::from(scrolled.scroll_height()))
}

/// How many rows to load again of the `loaded` ones for a reader who has `seen` some: those and a page of `size` more, so
/// nothing they look at goes.
#[must_use]
pub fn rows_wanted(loaded: usize, seen: usize, size: usize) -> usize {
    (seen + size).min(loaded)
}

#[cfg(test)]
mod tests {
    use super::{above, rows_wanted};

    #[test]
    fn a_reader_at_the_top_of_thousands_needs_two_pages() {
        let seen = above(6000, 800.0, 400_000.0);
        assert_eq!(seen, 12);
        assert_eq!(rows_wanted(6000, seen, 60), 72);
        assert_eq!(above(6000, 400_000.0, 400_000.0), 6000);
        assert_eq!(rows_wanted(6000, 6000, 60), 6000);
    }

    #[test]
    fn a_page_without_a_height_has_everything_seen() {
        assert_eq!(above(10, 0.0, 0.0), 10);
        assert_eq!(above(10, -5.0, 100.0), 0);
        assert_eq!(above(0, 5.0, 100.0), 0);
        assert_eq!(rows_wanted(0, 0, 60), 0);
    }
}
