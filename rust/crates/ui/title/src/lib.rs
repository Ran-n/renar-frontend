/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:14.364268
+ Revised: 	2026/12/24 09:41:14.364268
*/

//! A title's page: its banner and facts, its cast, its episodes and what readers say.
//!
//! What the library already knows is drawn at once; each part then fills in as its own request answers.

mod activity;
mod episodes;
mod header;

use dioxus::prelude::*;
use renar_model_library::Entry;
use renar_platform_api::Api;
use renar_ui_shared::{IconButton, Nav, Picture, Screen, Symbol};

use activity::Comments;
use episodes::Episodes;
use header::{Banner, Facts};

/// The page of the title `entry` is about.
#[component]
pub fn TitleScreen(entry: Entry) -> Element {
    let nav = use_context::<Nav>();
    let api = use_context::<Api>();
    let id = entry.id;
    let fresh = use_resource(move || {
        let api = api.clone();
        async move { api.entry(id).await.ok() }
    });
    let entry = fresh.read().clone().flatten().unwrap_or(entry);
    rsx! {
        div { class: "screen",
            header { class: "bar",
                IconButton { symbol: Symbol::Back, label: "Back", onclick: move |_| nav.go(Screen::Library) }
                h1 { {entry.display_title.clone()} }
                IconButton { symbol: Symbol::Add, label: "Add to list" }
                IconButton { symbol: Symbol::Share, label: "Share" }
                IconButton {
                    symbol: if entry.is_favorite { Symbol::Heart } else { Symbol::HeartOutline }, label: "Favorite",
                }
            }
            main { class: "page",
                Banner { entry: entry.clone() }
                if let Some(title) = entry.title_id {
                    Catalog { entry: entry.clone(), title }
                    Comments { kind: entry.media_type, title }
                }
            }
        }
    }
}

/// The parts only a title the catalog knows has.
#[component]
fn Catalog(entry: Entry, title: i64) -> Element {
    let api = use_context::<Api>();
    let details = use_resource(move || {
        let api = api.clone();
        async move { api.details(title).await.unwrap_or_default() }
    });
    let details = details.read().clone().unwrap_or_default();
    rsx! {
        Facts { entry: entry.clone(), title, details: details.clone() }
        if let Some(overview) = details.overview.clone().filter(|text| !text.is_empty()) {
            h2 { "Overview" }
            div { {overview} }
        }
        Cast { title }
        if let Some(seasons) = details.seasons.clone().filter(|seasons| !seasons.is_empty()) {
            Episodes { entry: entry.id, title, seasons, first: entry.current_season.unwrap_or(1) }
        }
    }
}

#[component]
fn Cast(title: i64) -> Element {
    let api = use_context::<Api>();
    let credits = use_resource(move || {
        let api = api.clone();
        async move { api.credits(title).await.unwrap_or_default() }
    });
    let credits = credits.read().clone().unwrap_or_default();
    let people = credits.directors.iter().chain(&credits.cast);
    rsx! {
        if !credits.cast.is_empty() || !credits.directors.is_empty() {
            h2 { "Cast & crew" }
            div { class: "people",
                for (index , person) in people.enumerate() {
                    div { class: "person", key: "{index}-{person.id}",
                        div { class: "face", Picture { path: person.profile_url.clone(), fallback: Symbol::Person } }
                        {person.name.clone()}
                        small { {person.character.clone()} }
                    }
                }
            }
        }
    }
}
