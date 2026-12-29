/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:36.543778
+ Revised: 	2026/12/29 16:29:20.093025
*/

//! What each badge looks like: a hexagon in the colours of its level, with the poster of its series or a drawing in it, and
//! a small sign that says which badge it is.

use dioxus::prelude::*;
use renar_model_api::Badge;
use renar_ui_shared::{Icon, Picture, Symbol};

use super::level::{Level, STREAK, YEAR};

/// The posters in the picture of a year.
const IN_A_YEAR: usize = 6;
/// From this size on a poster is asked for larger.
const LARGE: u32 = 90;

/// The sign of each badge, drawn on 24 by 24.
const ON_AIR: &str = "M12 9a3 3 0 0 0-1.2 5.75V21h2.4v-6.25A3 3 0 0 0 12 9zM7.1 7.1a7 7 0 0 0 0 9.8l1.4-1.4a5 5 0 0 1 0-7zM16.9 7.1l-1.4 1.4a5 5 0 0 1 0 7l1.4 1.4a7 7 0 0 0 0-9.8zM4.2 4.2a11 11 0 0 0 0 15.6l1.4-1.4a9 9 0 0 1 0-12.8zM19.8 4.2l-1.4 1.4a9 9 0 0 1 0 12.8l1.4 1.4a11 11 0 0 0 0-15.6z";
const BINGE: &str = "M5 11h14l-2 10.5H7zM8 5a3 3 0 0 0-2.9 4.5h13.9A2.8 2.8 0 0 0 16.3 5.4 3.5 3.5 0 0 0 10.2 5.9 3 3 0 0 0 8 5z";
const PREMIERE: &str = "M12 2l3 6.6 7 .8-5.2 4.8 1.4 7L12 17.7 5.8 21.2l1.4-7L2 9.4l7-.8z";
const FINALE: &str = "M3 3h18v3H3zM4 7h7c0 6-2 9-5 10v4H4zM20 7h-7c0 6 2 9 5 10v4h2z";
const REWIND: &str = "M11.5 4.5v15L1.5 12zM21.5 4.5v15l-10-7.5z";
const PARCEL: &str = "M12 1.5 2.5 6.3 12 11l9.5-4.7zM2 8.2v9.3l9 4.7v-9.5zM22 8.2v9.3l-9 4.7v-9.5z";
const FLAME: &str = "M13.5.7s.700 2.6.7 4.8c0 2-1.3 3.7-3.4 3.7S7.2 7.5 7.2 5.5C5.2 7.5 4 10.6 4 14a8 8 0 0 0 16 0c0-5.4-2.6-10.2-6.5-13.3z";
const CUP: &str = "M5 4h14v3h3c0 4-1.5 6-4.3 6.3A6 6 0 0 1 13.3 16v2.5H17V21H7v-2.5h3.7V16a6 6 0 0 1-4.4-2.7C3.5 13 2 11 2 7h3z";

/// On a badge that has everything its show allows.
const TICK: &str = "M9.6 18.6 3.4 12.4l2.5-2.5 3.7 3.7 8.5-8.5 2.5 2.5z";

fn sign(code: &str) -> Option<&'static str> {
    Some(match code {
        "on_air" => ON_AIR,
        "binge" => BINGE,
        "premiere_night" => PREMIERE,
        "finale" => FINALE,
        "time_traveller" => REWIND,
        "fresh_from_the_future" => PARCEL,
        STREAK => FLAME,
        YEAR => CUP,
        _ => return None,
    })
}

/// The drawing of a badge that isn't about one series; `None` for one newer than this version.
fn drawing(code: &str) -> Option<&'static str> {
    Some(match code {
        "premiere_night" => include_str!("../art/premiere_night.svg"),
        "finale" => include_str!("../art/finale.svg"),
        "time_traveller" => include_str!("../art/time_traveller.svg"),
        "fresh_from_the_future" => include_str!("../art/fresh_from_the_future.svg"),
        STREAK => include_str!("../art/daily_streak.svg"),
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

fn poster(title: i64, size: u32) -> String {
    let width = if size > LARGE { "w342" } else { "w185" };
    format!("/images/titles/{title}/poster?size={width}")
}

/// The class with the colours of `badge`; empty for a level newer than this version.
fn look(badge: &Badge) -> &'static str {
    if badge.code == YEAR {
        return "stats-rainbow";
    }
    Level::of(badge).map_or("", Level::look)
}

/// `badge`, `size` pixels across. One that has everything its show allows has a tick at its shoulder.
#[component]
pub fn Art(badge: Badge, size: u32) -> Element {
    rsx! {
        span { class: "stats-badge {look(&badge)}", style: "--size: {size}px", aria_hidden: true,
            span { class: "stats-rim",
                span { class: "stats-face", Face { badge: badge.clone(), size } }
            }
            if let Some(sign) = sign(&badge.code) {
                span { class: "stats-sign", svg { view_box: "0 0 24 24", path { d: sign } } }
            }
            if badge.is_complete {
                span { class: "stats-whole", svg { view_box: "0 0 24 24", path { d: TICK } } }
            }
        }
    }
}

/// What the hexagon has in it. A badge newer than this version shows a medal.
#[component]
fn Face(badge: Badge, size: u32) -> Element {
    if badge.code == YEAR {
        return rsx! { YearFace { year: badge.tier, titles: badge.most_watched, size } };
    }
    if let Some(title) = &badge.title {
        return rsx! { Picture { path: poster(title.id, size), fallback: Symbol::Tv } };
    }
    let Some(svg) = drawing(&badge.code) else {
        return rsx! { Icon { symbol: Symbol::Medal, size: size / 2 } };
    };
    rsx! {
        img { src: address(svg), alt: "", draggable: false }
        if badge.code == STREAK {
            b { class: if badge.tier > 999 { "stats-long" }, "{badge.tier}" }
        }
    }
}

/// The posters of what was watched most in `year`, with the year across them. Fewer than the picture has room for come
/// again.
#[component]
fn YearFace(year: i32, titles: Vec<i32>, size: u32) -> Element {
    let every = titles.iter().cycle().take(IN_A_YEAR).copied();
    rsx! {
        span { class: "stats-posters",
            for (place, title) in every.enumerate() {
                span { key: "{place}", Picture { path: poster(title.into(), size), fallback: Symbol::Tv } }
            }
        }
        b { "{year}" }
    }
}

#[cfg(test)]
mod tests {
    use super::{address, drawing, sign};

    #[test]
    fn a_drawing_s_colours_are_not_read_as_the_end_of_its_address() {
        let address = address("<svg>\n<path fill=\"#fff\" width=\"50%\"/></svg>");
        assert_eq!(
            address,
            "data:image/svg+xml,<svg> <path fill=\"%23fff\" width=\"50%25\"/></svg>"
        );
    }

    #[test]
    fn only_the_badges_of_this_version_have_a_sign_and_a_drawing() {
        assert!(sign("binge").is_some() && drawing("finale").is_some());
        for code in ["time_traveller", "fresh_from_the_future"] {
            assert!(sign(code).is_some() && drawing(code).is_some(), "{code}");
        }
        assert!(sign("night_owl").is_none() && drawing("night_owl").is_none());
    }
}
