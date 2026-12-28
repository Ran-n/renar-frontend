/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.548186
+ Revised: 	2026/12/28 07:30:17.851031
*/

//! What a title is: when it comes out, its genres and facts, and what it tells.

use dioxus::prelude::*;
use renar_ui_shared::use_words;

use crate::facts;
use crate::page::use_this_page;

/// The pill of a title still to come, its genres, and the line with its seasons and whether it goes on.
#[component]
pub fn Facts() -> Element {
    let words = use_words();
    let page = use_this_page();
    let (details, entry) = (page.details.read(), page.entry.read());
    let (details, entry) = (details.came().map(|details| &**details), entry.as_ref());
    let of_details = details
        .map(|details| details.genres.clone())
        .filter(|genres| !genres.is_empty());
    let genres = of_details
        .or_else(|| entry.map(|entry| entry.genres.clone()))
        .unwrap_or_default();
    let word = details.and_then(|details| details.show_status.as_deref());
    let word = word.or_else(|| entry.and_then(|entry| entry.show_status.as_deref()));
    let state = facts::state_of(
        word,
        details.and_then(|details| details.last_air_year),
        words,
    );
    let counts = facts::counts(details, entry, words);
    rsx! {
        if let Some(upcoming) = facts::upcoming(details, entry, words) {
            p { class: "title-upcoming", {upcoming} }
        }
        if !genres.is_empty() {
            div { class: "genres sideways", onpointerdown: move |event| event.stop_propagation(),
                for genre in genres {
                    span { key: "{genre}", {words.genre(&genre)} }
                }
            }
        }
        if !counts.is_empty() || state.is_some() {
            p { class: "dim",
                {counts.clone()}
                if !counts.is_empty() && state.is_some() {
                    " · "
                }
                if let Some(state) = state {
                    span { class: if state.ended { "title-ended" } else { "title-airing" }, {state.text} }
                }
            }
        }
    }
}

/// How long it lasts and what it is about.
#[component]
pub fn Overview() -> Element {
    let words = use_words();
    let page = use_this_page();
    let (details, entry) = (page.details.read(), page.entry.read());
    let (details, entry) = (details.came(), entry.as_ref());
    let minutes = details.and_then(|details| details.runtime_minutes);
    let minutes = minutes.or(entry.and_then(|entry| entry.runtime_minutes));
    let full = |text: Option<&String>| text.filter(|text| !text.is_empty()).cloned();
    let overview = full(details.and_then(|details| details.overview.as_ref()));
    let overview = overview.or_else(|| full(entry.and_then(|entry| entry.overview.as_ref())));
    let tagline = full(details.and_then(|details| details.tagline.as_ref()));
    let tagline = tagline.or_else(|| full(entry.and_then(|entry| entry.tagline.as_ref())));
    rsx! {
        if let Some(length) = facts::length(page.kind(), minutes, words) {
            p { class: "dim title-length", {length} }
        }
        if let Some(overview) = overview {
            h2 { {words.tr("Overview")} }
            if let Some(tagline) = tagline {
                p { class: "dim title-tagline", dir: "auto", {tagline} }
            }
            p { class: "title-text", dir: "auto", {overview} }
        }
    }
}
