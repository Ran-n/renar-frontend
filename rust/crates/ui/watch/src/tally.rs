/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:48.280315
+ Revised: 	2026/12/25 02:50:48.280315
*/

//! The mark of a rewatch button: two strokes struck through, as somebody counts on paper.

use dioxus::prelude::*;

/// Dim until something was watched again; `count` says how many times.
#[component]
pub fn Tally(count: i32) -> Element {
    rsx! {
        svg { class: if count > 0 { "watch-tally on" } else { "watch-tally" }, width: "32", height: "32",
            view_box: "0 0 32 32", "aria-hidden": "true",
            path { d: "M12 5.3v21.4M20 5.3v21.4M8 22.7l16-13.4", fill: "none", stroke: "currentColor", stroke_width: "4",
                stroke_linecap: "round",
            }
        }
    }
}
