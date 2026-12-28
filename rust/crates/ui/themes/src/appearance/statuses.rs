/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.130132
+ Revised: 	2026/12/28 05:36:15.343497
*/

//! A colour for each status.

use dioxus::prelude::*;
use renar_model_api::{Status, User};
use renar_model_theme::Hex;
use renar_ui_home::ColourPicker;
use renar_ui_profile::{Badge, PREMIUM};
use renar_ui_shared::{Nav, Screen, use_words};

use super::picks::{For, Picks};
use crate::locked::Locked;

/// The theme's colour for `status`.
const fn accent(status: Status) -> &'static str {
    match status {
        Status::WantToWatch => "var(--accent-blue)",
        Status::Watching => "var(--accent-yellow)",
        Status::Paused | Status::Unknown => "var(--accent-gray)",
        Status::Completed => "var(--accent-green)",
        Status::Dropped => "var(--accent-red)",
    }
}

/// Every status with its colours, or without premium only as the theme paints it.
#[component]
pub fn Statuses(user: User, colours: Vec<String>, picks: Picks) -> Element {
    let words = use_words();
    rsx! {
        if user.is_premium {
            p { class: "dim",
                {words.tr("Choose an accent color for each status. It shows up as the badge bar on Library cards.")}
            }
            for status in Status::ALL {
                Row { key: "{status.wire()}", status, user: user.clone(), colours: colours.clone(), picks }
            }
        } else {
            Locked { line: words.tr("Custom status colors are a Premium feature.") }
            for status in Status::ALL {
                LockedRow { key: "{status.wire()}", status }
            }
        }
    }
}

#[component]
fn Row(status: Status, user: User, colours: Vec<String>, picks: Picks) -> Element {
    let words = use_words();
    let what = For::Status(status.wire());
    let current = picks.colour(what, &user);
    rsx! {
        section { class: "themes-part themes-beside",
            Miniature { colour: current.clone(), theme: accent(status) }
            ColourPicker { name: words.tr(status.label()), palette: colours, current, fallback: accent(status),
                onpick: move |colour: Option<String>| picks.pick(what, colour),
            }
        }
    }
}

#[component]
fn LockedRow(status: Status) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    rsx! {
        button { class: "themes-part themes-locked-row", r#type: "button", onclick: move |_| nav.go(Screen::Premium),
            span { class: "themes-row",
                Miniature { theme: accent(status) }
                strong { {words.tr(status.label())} }
                Badge { art: PREMIUM, size: 16, label: words.tr("Premium") }
            }
        }
    }
}

/// A small copy of a library card, with its bar in the colour.
#[component]
fn Miniature(colour: Option<String>, theme: &'static str) -> Element {
    rsx! {
        span { class: "themes-miniature",
            i { class: edge(colour.as_ref()), style: "background-color: {css(colour.as_ref(), theme)};" }
        }
    }
}

/// A colour of the reader's, or the theme's own as CSS says it.
fn css(own: Option<&String>, theme: &str) -> String {
    own.cloned().unwrap_or_else(|| theme.to_owned())
}

/// The class that keeps `colour` visible on any surface.
fn edge(colour: Option<&String>) -> &'static str {
    let colour = colour.and_then(|colour| colour.parse::<Hex>().ok());
    if colour.is_some_and(Hex::needs_halo) {
        "themes-edged"
    } else {
        ""
    }
}
