/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:29.301614
+ Revised: 	2026/12/29 16:29:19.337635
*/

//! The large card: what was watched last, over its backdrop. The setting's preview draws this same card without
//! [`Actions`], so the two can't drift apart.

use dioxus::prelude::*;
use renar_model_api::Kind;
use renar_platform_api::{PictureSize, sized};
use renar_ui_shared::{Icon, Picture, Symbol, said_of, symbol_of, use_words};

use crate::colours::ProgressColours;
use crate::indicator::Indicator;
use crate::progress::ProgressStyle;

/// Where a card is drawn.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Place {
    /// The large card, over a picture.
    Hero,
    /// A row, on a plain surface.
    Row,
}

/// What a film's or a series' card shows.
#[derive(Debug, Clone, PartialEq)]
pub struct Face {
    /// What it is.
    pub kind: Kind,
    /// Its name.
    pub title: String,
    /// The next episode; empty for none.
    pub meta: String,
    /// That it leaked, with its official day; `None` for one that didn't.
    pub leaked: Option<String>,
    /// Its poster's address.
    pub poster: Option<String>,
    /// Its backdrop's address.
    pub backdrop: Option<String>,
    /// Whether it is one of the reader's favourites.
    pub is_favorite: bool,
    /// How its progress is drawn.
    pub style: ProgressStyle,
    /// How much of the season is watched, 0 to 1.
    pub season: Option<f64>,
    /// How much of the whole series is.
    pub series: Option<f64>,
}

impl Face {
    /// Whether there is any progress to draw.
    pub const fn has_progress(&self) -> bool {
        self.season.is_some() || self.series.is_some()
    }
}

/// What a card does.
#[derive(Clone, Copy, PartialEq)]
pub struct Actions {
    /// The card was pressed.
    pub onopen: EventHandler,
    /// Its poster was.
    pub onposter: EventHandler,
    /// Its button was.
    pub onwatch: EventHandler,
    /// Whether the button waits for the server.
    pub is_busy: bool,
}

/// The poster, a way to the title's page where there is one.
#[component]
pub fn Poster(face: Face, actions: Option<Actions>) -> Element {
    let path = face.poster.as_deref();
    let path = path.map(|path| sized(path, PictureSize("w92")).into_owned());
    let picture = rsx! { Picture { path, fallback: symbol_of(face.kind) } };
    match actions {
        Some(actions) => rsx! {
            button { class: "home-poster", r#type: "button", aria_label: face.title, onclick: move |_| actions.onposter.call(()),
                {picture}
            }
        },
        None => rsx! { div { class: "home-poster", {picture} } },
    }
}

/// The whole card's press, under its other buttons.
#[component]
pub fn OpenArea(title: String, actions: Option<Actions>) -> Element {
    rsx! {
        if let Some(actions) = actions {
            button { class: "home-open", r#type: "button", aria_label: title, onclick: move |_| actions.onopen.call(()) }
        }
    }
}

/// The large card.
#[component]
pub fn Hero(face: Face, colours: ProgressColours, actions: Option<Actions>) -> Element {
    let art = face.backdrop.as_deref().or(face.poster.as_deref());
    let art = art.map(|path| sized(path, PictureSize("w780")).into_owned());
    let has_rings = face.style == ProgressStyle::Rings;
    let indicator = rsx! {
        if face.has_progress() {
            Indicator { style: face.style, season: face.season, series: face.series, colours: colours.clone(), place: Place::Hero }
        }
    };
    rsx! {
        article { class: "home-hero",
            Picture { path: art, fallback: symbol_of(face.kind) }
            div { class: "home-shade" }
            OpenArea { title: face.title.clone(), actions }
            Poster { face: face.clone(), actions }
            if has_rings {
                div { class: "home-hero-rings", {indicator.clone()} }
            }
            Labels { is_favorite: face.is_favorite, colours: colours.clone() }
            div { class: "home-hero-words",
                strong { dir: "auto", {face.title.clone()} }
                if !face.meta.is_empty() || face.leaked.is_some() {
                    small {
                        if let Some(leaked) = &face.leaked {
                            b { class: "home-leaked", {leaked.clone()} }
                            if !face.meta.is_empty() {
                                " · "
                            }
                        }
                        {face.meta.clone()}
                    }
                }
                div { class: if has_rings { "home-no-strip" } else { "home-strip" },
                    if !has_rings {
                        {indicator}
                    }
                }
                WatchButton { kind: face.kind, title: face.title, colours, actions }
            }
        }
    }
}

#[component]
fn Labels(is_favorite: bool, colours: ProgressColours) -> Element {
    let words = use_words();
    let ProgressColours {
        status, on_status, ..
    } = colours;
    rsx! {
        div { class: "home-labels",
            if is_favorite {
                Icon { symbol: Symbol::Heart, size: 16, name: words.tr("Favorite") }
            }
            span { style: "background-color: {status}; color: {on_status}", {words.tr("CONTINUE")} }
        }
    }
}

#[component]
fn WatchButton(
    kind: Kind,
    title: String,
    colours: ProgressColours,
    actions: Option<Actions>,
) -> Element {
    let words = use_words();
    let ProgressColours {
        status, on_status, ..
    } = colours;
    let text = if matches!(kind, Kind::Film | Kind::Unknown) {
        words.tr("Mark as watched")
    } else {
        words.tr("Mark next episode watched")
    };
    let is_busy = actions.is_some_and(|actions| actions.is_busy);
    rsx! {
        button {
            class: "home-watch", r#type: "button", aria_label: said_of(text, &title), style: "background-color: {status}; color: {on_status}",
            aria_busy: is_busy, disabled: is_busy || actions.is_none(),
            onclick: move |_| if let Some(actions) = actions { actions.onwatch.call(()) },
            Icon { symbol: Symbol::Tick, size: 14 }
            {text}
        }
    }
}
