/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:36.543778
+ Revised: 	2026/12/25 02:50:36.543778
*/

//! The drawing of each badge, in the ring of its tier.

use dioxus::prelude::*;
use renar_model_api::Badge;
use renar_ui_shared::{Icon, Symbol};

use super::words::tier_of;

/// The drawing of the badge `code`; `None` for one newer than this version.
fn drawing(code: &str) -> Option<&'static str> {
    Some(match code {
        "on_air" => include_str!("../art/on_air.svg"),
        "binge" => include_str!("../art/binge.svg"),
        "premiere_night" => include_str!("../art/premiere_night.svg"),
        "finale" => include_str!("../art/finale.svg"),
        "daily_streak" => include_str!("../art/daily_streak.svg"),
        _ => return None,
    })
}

/// `svg` as an address a picture can show. Drawn inside the page, two of the same would share the names in them.
fn address(svg: &str) -> String {
    let svg = svg
        .replace('%', "%25")
        .replace('#', "%23")
        .replace(['\r', '\n'], " ");
    format!("data:image/svg+xml,{svg}")
}

const fn ring(tier: Option<i32>) -> &'static str {
    match tier {
        Some(1) => "stats-badge stats-bronze",
        Some(2) => "stats-badge stats-silver",
        Some(3) => "stats-badge stats-gold",
        _ => "stats-badge",
    }
}

/// The drawing of `badge`, `size` pixels across. One without a drawing shows a medal.
#[component]
pub fn Art(badge: Badge, size: u32) -> Element {
    let width = ((size + 8) / 16).max(2);
    let gap = (width / 2).max(1);
    rsx! {
        span { class: ring(tier_of(&badge)),
            style: "width: {size}px; height: {size}px; border-width: {width}px; padding: {gap}px",
            if let Some(svg) = drawing(&badge.code) {
                img { src: address(svg), alt: "", draggable: false }
            } else {
                Icon { symbol: Symbol::Medal, size: size - 2 * (width + gap) }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{address, drawing};

    #[test]
    fn a_drawing_s_colours_are_not_read_as_the_end_of_its_address() {
        let address = address("<svg>\n<path fill=\"#fff\" width=\"50%\"/></svg>");
        assert_eq!(
            address,
            "data:image/svg+xml,<svg> <path fill=\"%23fff\" width=\"50%25\"/></svg>"
        );
    }

    #[test]
    fn only_the_badges_of_this_version_have_a_drawing() {
        assert!(drawing("binge").is_some());
        assert!(drawing("night_owl").is_none());
    }
}
