/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:43.204119
+ Revised: 	2026/12/25 02:50:43.204119
*/

//! A rating of 1 to 100 as others are shown it: a small arc, or a pill in a colour that says how good it is.

use dioxus::prelude::*;

/// The arc's length, half a circle of radius 23.
const LENGTH: f64 = 72.257;

/// The class of the pill's colour. The bands are the same in every theme: they say how good the title is.
const fn band(rating: i32) -> &'static str {
    match rating {
        ..=24 => "stats-chip stats-garnet",
        25..=49 => "stats-chip stats-bad",
        50..=59 => "stats-chip stats-poor",
        60..=69 => "stats-chip stats-fair",
        70..=79 => "stats-chip stats-good",
        80..=89 => "stats-chip stats-great",
        90..=98 => "stats-chip stats-superb",
        99 => "stats-chip stats-tyrian",
        _ => "stats-chip stats-perfect",
    }
}

/// The rating in a pill, named by `name` for a screen reader.
#[component]
pub fn Chip(rating: i32, name: String) -> Element {
    let rating = rating.clamp(0, 100);
    let said = format!("{name}: {rating}");
    rsx! {
        span { class: band(rating), role: "img", title: "{name}", aria_label: said, "{rating}" }
    }
}

/// The rating under an arc as long as it is high.
#[component]
pub fn Arc(rating: i32) -> Element {
    let rating = rating.clamp(0, 100);
    let drawn = LENGTH * f64::from(rating) / 100.0;
    rsx! {
        span { class: "stats-arc",
            svg { width: 60, height: 40, view_box: "0 0 60 40", "aria-hidden": "true",
                path { d: "M7 29a23 23 0 0 1 46 0" }
                if rating > 0 {
                    path { d: "M7 29a23 23 0 0 1 46 0", stroke_dasharray: "{drawn:.2} 100" }
                }
            }
            b { "{rating}" }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::band;

    #[test]
    fn each_band_starts_after_the_last_one_ends() {
        let ends = [24, 49, 59, 69, 79, 89, 98, 99];
        for end in ends {
            assert_ne!(band(end), band(end + 1), "{end}");
        }
        assert_eq!(band(0), band(24));
    }
}
