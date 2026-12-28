/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:35.044169
+ Revised: 	2026/12/28 07:30:15.597443
*/

//! What the people the reader follows did last.

use dioxus::prelude::*;
use renar_model_api::FeedEntry;
use renar_ui_profile::Username;
use renar_ui_shared::{Nav, Picture, Symbol, use_words};
use renar_ui_stats::{Arc, Loaded, Scroll, Tail, day_of};
use renar_ui_watch::day_text;

use crate::Social;
use crate::face::face_in;
use crate::wording::{progress, verb};

/// The feed.
#[component]
pub fn FeedList() -> Element {
    let words = use_words();
    let list = use_context::<Social>().feed;
    let rows = list.rows.read().clone().unwrap_or_default();
    let empty = rsx! {
        p { class: "stats-nothing", {words.tr("Your feed is empty — follow people in Find!")} }
    };
    rsx! {
        Scroll { list,
            Loaded { list, empty,
                div { class: "social-cards",
                    for entry in rows {
                        Item { key: "{entry.item_id}", entry }
                    }
                }
                Tail { list, says_end: true }
            }
        }
    }
}

/// Someone and a title: a press opens who it was.
#[component]
fn Item(entry: FeedEntry) -> Element {
    let nav = use_context::<Nav>();
    let social = use_context::<Social>();
    let lang = use_words().lang();
    let face = face_in(&entry);
    let did = verb(&entry, lang).to_owned();
    let poster = entry.poster_url.clone();
    let (id, name) = (entry.user_id, entry.username.clone());
    rsx! {
        button { class: "social-card", r#type: "button",
            onclick: move |_| nav.go(social.page_of(id, &name)),
            span { class: "stats-poster social-poster", Picture { path: poster, fallback: Symbol::Film } }
            span { class: "stats-grow",
                span { class: "social-did",
                    Username { face, size: 14 }
                    span {
                        "{did} "
                        bdi { {entry.title.clone()} }
                    }
                }
                Subtitle { entry }
            }
        }
    }
}

/// How far they are and their rating, or the day when there is neither.
#[component]
fn Subtitle(entry: FeedEntry) -> Element {
    let words = use_words();
    let rating = entry.rating.filter(|rating| *rating != 0);
    let progress = progress(&entry, words.lang());
    let text = if progress.is_empty() && rating.is_none() {
        day_text(day_of(entry.updated_at, None), words)
    } else {
        progress
    };
    rsx! { Line { text, rating } }
}

/// The small line under a title: `text`, and the rating after it.
#[component]
pub fn Line(text: String, rating: Option<i32>) -> Element {
    rsx! {
        small { class: "social-line",
            if !text.is_empty() {
                span { {text.clone()} }
            }
            if let Some(rating) = rating {
                if !text.is_empty() {
                    span { class: "social-dot", "·" }
                }
                Arc { rating }
            }
        }
    }
}
