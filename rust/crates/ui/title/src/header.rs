/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:14.260385
+ Revised: 	2026/12/25 01:41:28.395708
*/

//! The banner, and the facts and the reader's own marks under it.

use dioxus::prelude::*;
use renar_model_api::{Details, Entry, Kind};
use renar_model_i18n::fill;
use renar_platform_api::{Api, TitleRef};
use renar_ui_shared::{Icon, Picture, Symbol, Words, symbol_of, use_words};

use crate::reference;

/// The backdrop with the poster and the name over it.
#[component]
pub fn Banner(entry: Entry) -> Element {
    let year = entry
        .year
        .map(|year| format!(" ({year})"))
        .unwrap_or_default();
    rsx! {
        div { class: "banner",
            Picture { path: entry.backdrop_url.clone(), fallback: Symbol::Film }
            div { class: "shade" }
            div { class: "front",
                div { class: "poster",
                    Picture { path: entry.poster_url.clone(), fallback: symbol_of(entry.media_type) }
                }
                h1 { "{entry.display_title}{year}" }
            }
        }
    }
}

/// Genres, facts, the reader's status, rating and progress, and the scores.
#[component]
pub fn Facts(entry: Entry, title: i64, details: Option<Details>) -> Element {
    let words = use_words();
    let line = details.as_ref().map(|details| facts(details, words));
    let per = if entry.media_type == Kind::Film {
        "min"
    } else {
        "min/ep"
    };
    let rating = entry
        .rating
        .map_or_else(|| words.tr("Rate").to_owned(), |rating| rating.to_string());
    rsx! {
        div { class: "genres",
            for genre in details.iter().flat_map(|details| &details.genres) {
                span { key: "{genre}", {genre.clone()} }
            }
        }
        p { class: "dim", {line} }
        div { class: "actions",
            div { class: "status", {words.tr(entry.status.label())} }
            div { class: "action", Icon { symbol: Symbol::Star } {rating} }
            div { class: "action", Icon { symbol: Symbol::Rewatch } {words.tr("Rewatch")} }
        }
        Progress { entry: entry.clone() }
        Scores { title: reference(&entry, title), vote: details.as_ref().and_then(|details| details.vote_average) }
        if let Some(minutes) = details.as_ref().and_then(|details| details.runtime_minutes) {
            p { class: "dim", "{minutes} {per}" }
        }
    }
}

/// The facts line: seasons, episodes, whether a series goes on.
fn facts(details: &Details, words: Words) -> String {
    let counted = |count: Option<i32>, one: &'static str, many: &'static str, name: &str| {
        let count = count?;
        let text = words.tr(if count == 1 { one } else { many });
        Some(fill(text, &[(name, &count.to_string())]))
    };
    let parts = [
        counted(
            details.total_seasons,
            "1 season",
            "{seasons} seasons",
            "seasons",
        ),
        counted(details.total_episodes, "1 episode", "{n} episodes", "n"),
        details.show_status.clone(),
    ];
    parts
        .into_iter()
        .flatten()
        .collect::<Vec<_>>()
        .join(" \u{b7} ")
}

#[component]
fn Progress(entry: Entry) -> Element {
    let total = entry
        .total_episodes
        .filter(|&total| total > 0 && entry.media_type == Kind::TvShow);
    let Some(total) = total else { return rsx! {} };
    let share = (f64::from(entry.episodes_watched) / f64::from(total)).min(1.0) * 100.0;
    rsx! {
        div { class: "line", i { width: "{share}%" } }
        p { class: "dim", "{entry.episodes_watched}/{total} episodes \u{b7} {share:.0}%" }
    }
}

#[component]
fn Scores(title: TitleRef, vote: Option<i32>) -> Element {
    let api = use_context::<Api>();
    let ratings = use_resource(move || {
        let (api, title) = (api.clone(), title.clone());
        async move { api.ratings(&title).await.unwrap_or_default() }
    });
    let average = ratings.read().as_ref().and_then(|ratings| ratings.average);
    rsx! {
        div { class: "scores",
            if let Some(average) = average { span { "Renar {average}" } }
            if let Some(vote) = vote { span { "TMDB {vote}" } }
        }
    }
}
