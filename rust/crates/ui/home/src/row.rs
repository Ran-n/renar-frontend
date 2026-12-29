/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:29.739220
+ Revised: 	2026/12/29 16:29:19.494038
*/

//! A row of the rest that is under way. As with the large card, the setting's preview draws it without [`Actions`].

use dioxus::prelude::*;
use renar_model_api::Kind;
use renar_ui_shared::{Icon, Symbol, said_of, use_words};

use crate::colours::ProgressColours;
use crate::hero::{Actions, Face, OpenArea, Place, Poster};
use crate::indicator::Indicator;
use crate::progress::ProgressStyle;

/// The compact card.
#[component]
pub fn Row(face: Face, colours: ProgressColours, actions: Option<Actions>) -> Element {
    let words = use_words();
    let has_rings = face.style == ProgressStyle::Rings;
    let indicator = rsx! {
        Indicator { style: face.style, season: face.season, series: face.series, colours, place: Place::Row }
    };
    rsx! {
        article { class: "home-row",
            OpenArea { title: face.title.clone(), actions }
            Poster { face: face.clone(), actions }
            if has_rings && face.has_progress() {
                {indicator.clone()}
            }
            div { class: "home-row-words",
                div { class: "home-row-title",
                    strong { dir: "auto", {face.title.clone()} }
                    if face.is_favorite {
                        Icon { symbol: Symbol::Heart, size: 13, name: words.tr("Favorite") }
                    }
                }
                small { {face.meta.clone()} }
                if let Some(leaked) = &face.leaked {
                    small { class: "home-leaked", {leaked.clone()} }
                }
                if !has_rings && face.has_progress() {
                    div { class: "home-strip", {indicator} }
                }
            }
            WatchIcon { kind: face.kind, title: face.title, actions }
        }
    }
}

/// Not an `IconButton`: one that does nothing looks unavailable, and the preview's must look like the real one.
#[component]
fn WatchIcon(kind: Kind, title: String, actions: Option<Actions>) -> Element {
    let words = use_words();
    let name = if matches!(kind, Kind::Film | Kind::Unknown) {
        words.tr("Mark as watched")
    } else {
        words.tr("Watched next episode")
    };
    let is_busy = actions.is_some_and(|actions| actions.is_busy);
    rsx! {
        button {
            class: "home-watch-icon", r#type: "button", aria_label: said_of(name, &title), title: name, aria_busy: is_busy,
            disabled: is_busy || actions.is_none(),
            onclick: move |_| if let Some(actions) = actions { actions.onwatch.call(()) },
            Icon { symbol: Symbol::CheckOutline }
        }
    }
}
