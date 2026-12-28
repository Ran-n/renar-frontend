/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:43.204119
+ Revised: 	2026/12/28 07:30:16.028294
*/

//! A rating of 1 to 100 as others are shown it: a small arc, or a pill in a colour that says how good it is.

use dioxus::prelude::*;
use renar_ui_shared::grade_band;

/// The arc's length, half a circle of radius 23.
const LENGTH: f64 = 72.257;

/// The rating in a pill of its band's colour, named by `name` for a screen reader.
#[component]
pub fn Chip(rating: i32, name: String) -> Element {
    let rating = rating.clamp(0, 100);
    let said = format!("{name}: {rating}");
    rsx! {
        span { class: "stats-chip grade-{grade_band(rating)}", role: "img", title: "{name}", aria_label: said, "{rating}" }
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
