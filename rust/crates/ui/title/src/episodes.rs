/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:48.890862
+ Revised: 	2026/12/28 07:30:17.768467
*/

//! A series' seasons and episodes, which can be read whether or not it is in the library.

mod tools;

use std::rc::Rc;

use dioxus::prelude::*;
use renar_model_api::{Episode, Kind, WatchedEpisode};
use renar_ui_shared::{Icon, Loading, Nav, Screen, Symbol, Words, use_words};
use renar_ui_talk::Failure;
use renar_ui_watch::{air_text, is_future};

use crate::asks::Ask;
use crate::check::{Check, Grade, Rewatch};
use crate::history::Spot;
use crate::marks::spot;
use crate::page::{Answer, use_this_page};
use crate::seasons::unaired;
use tools::Tools;

/// What the section has to show.
#[derive(Clone, Copy, PartialEq, Eq)]
enum Has {
    Nothing,
    Waiting,
    /// The catalog doesn't know the series.
    NoCatalog,
    Failed,
    Seasons,
}

/// The seasons and episodes of a series; nothing for a film.
#[component]
pub fn Episodes() -> Element {
    let words = use_words();
    let page = use_this_page();
    let has = use_memo(move || match &*page.details.read() {
        Answer::Waiting => Has::Waiting,
        Answer::Nothing => Has::NoCatalog,
        Answer::Failed => Has::Failed,
        Answer::Came(details) if details.seasons.as_ref().is_none_or(Vec::is_empty) => Has::Nothing,
        Answer::Came(_) => Has::Seasons,
    });
    if page.kind() != Kind::TvShow || has() == Has::Nothing {
        return rsx! {};
    }
    rsx! {
        h2 { {words.tr("Episodes")} }
        match has() {
            Has::Nothing => rsx! {},
            Has::Waiting => rsx! { div { class: "title-list", Loading {} } },
            Has::NoCatalog => rsx! { Unlinked {} },
            Has::Failed => rsx! { Failure { text: words.tr("Could not load episodes"), onretry: move |()| page.load() } },
            Has::Seasons => rsx! {
                Tools {}
                Season {}
            },
        }
    }
}

/// A series the catalog doesn't know, with the way to link the reader's own to one it knows.
#[component]
fn Unlinked() -> Element {
    let words = use_words();
    let page = use_this_page();
    rsx! {
        p { class: "dim", {words.tr("This show isn't linked to the catalog, so episodes and poster are unavailable.")} }
        if page.entry.read().is_some() {
            button { class: "title-outlined", r#type: "button", onclick: move |_| page.open(Ask::Link),
                Icon { symbol: Symbol::Link, size: 18 }
                {words.tr("Link to catalog")}
            }
        }
    }
}

/// The episodes of the open season.
#[component]
fn Season() -> Element {
    let words = use_words();
    let page = use_this_page();
    let season = (page.season)();
    let seasons = page.seasons.read();
    let answer = season
        .and_then(|season| seasons.get(&season))
        .unwrap_or(&Answer::Waiting);
    let history = page.history.read();
    let history = history.came().filter(|_| page.entry.read().is_some());
    rsx! {
        div { class: "title-list",
            match (answer, season) {
                (Answer::Came(episodes), _) => rsx! {
                    if let Some(unaired) = unaired(episodes, words) {
                        p { class: "title-unaired", {unaired} }
                    }
                    for episode in episodes.iter() {
                        Row {
                            key: "{episode.season}-{episode.episode}", episode: episode.clone(),
                            watch: history.and_then(|history| history.watched.get(&spot(episode)).cloned()),
                            markable: history.is_some(),
                        }
                    }
                },
                (Answer::Failed | Answer::Nothing, Some(season)) => rsx! {
                    Failure { text: words.tr("Could not load episodes"), onretry: move |()| page.open_season(season) }
                },
                _ => rsx! { Loading {} },
            }
        }
    }
}

/// When an episode aired, or that it is still to.
#[component]
pub fn AirLine(day: Option<String>) -> Element {
    let words = use_words();
    let day = day.filter(|day| !day.is_empty());
    let is_to_come = is_future(day.as_deref());
    let text = day.map(|day| air_line(&day, words));
    rsx! {
        if let Some(text) = text {
            small { class: if is_to_come { "title-unaired" }, {text} }
        }
    }
}

fn air_line(day: &str, words: Words) -> String {
    let aired = air_text(day, words);
    if is_future(Some(day)) {
        format!("{} · {aired}", words.tr("Unaired"))
    } else {
        aired
    }
}

/// An episode; pressing its name opens its page. `markable` once it is known what the reader has watched: marking from
/// a guess could wipe a grade.
#[component]
fn Row(episode: Rc<Episode>, watch: Option<WatchedEpisode>, markable: bool) -> Element {
    let nav = use_context::<Nav>();
    let page = use_this_page();
    let (season, number): Spot = spot(&episode);
    let class = if watch.is_some() {
        "episode seen"
    } else {
        "episode"
    };
    rsx! {
        div { class,
            if markable {
                Check { episode: episode.clone(), watch: watch.clone() }
            }
            span { class: "number", "{number}" }
            button { class: "name", r#type: "button",
                onclick: move |_| nav.go(Screen::Episode { title: Box::new(page.as_opening()), season, episode: number }),
                span { class: "title-one-line", dir: "auto", {episode.name.clone()} }
                AirLine { day: episode.air_date.clone() }
            }
            if markable {
                Grade { episode: episode.clone(), watch: watch.clone() }
                Rewatch { episode, watch }
            }
        }
    }
}
