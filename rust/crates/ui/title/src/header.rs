/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:14.260385
+ Revised: 	2026/12/24 09:41:14.260385
*/

//! The banner, and the facts and the reader's own marks under it.

use dioxus::prelude::*;
use renar_model_library::{Details, Entry, Kind};
use renar_platform_api::Api;
use renar_ui_shared::{Icon, Picture, Symbol, symbol_of};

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
pub fn Facts(entry: Entry, title: i64, details: Details) -> Element {
    let per = if entry.media_type == Kind::Film {
        "min"
    } else {
        "min/ep"
    };
    let rating = entry
        .rating
        .map_or_else(|| "Rate".to_owned(), |rating| rating.to_string());
    rsx! {
        div { class: "genres",
            for genre in details.genres.iter() {
                span { key: "{genre}", {genre.clone()} }
            }
        }
        p { class: "dim", {details.facts().join(" \u{b7} ")} }
        div { class: "actions",
            div { class: "status", {entry.status.label()} }
            div { class: "action", Icon { symbol: Symbol::Star } {rating} }
            div { class: "action", Icon { symbol: Symbol::Rewatch } "Rewatch" }
        }
        Progress { entry: entry.clone() }
        Scores { kind: entry.media_type, title, vote: details.vote_average }
        if let Some(minutes) = details.runtime_minutes {
            p { class: "dim", "{minutes} {per}" }
        }
    }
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
fn Scores(kind: Kind, title: i64, vote: Option<f64>) -> Element {
    let api = use_context::<Api>();
    let ratings = use_resource(move || {
        let api = api.clone();
        async move { api.ratings(kind, title).await.unwrap_or_default() }
    });
    let average = ratings.read().as_ref().and_then(|ratings| ratings.average);
    rsx! {
        div { class: "scores",
            if let Some(average) = average { span { "Renar {average:.0}" } }
            if let Some(vote) = vote { span { "TMDB {vote:.0}" } }
        }
    }
}
