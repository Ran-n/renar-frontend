/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:14.171568
+ Revised: 	2026/12/25 01:41:28.256761
*/

//! A series' seasons and episodes, with what the reader has watched.

use dioxus::prelude::*;
use futures_util::future::join;
use renar_model_api::{Episode, Season};
use renar_platform_api::Api;
use renar_ui_shared::{Icon, Symbol, use_words};

/// The season picker and the open season's episodes.
#[component]
pub fn Episodes(entry: i64, title: i64, seasons: Vec<Season>, first: i32) -> Element {
    let api = use_context::<Api>();
    let words = use_words();
    let mut open = use_signal(|| first);
    let loaded = use_resource(move || {
        let (api, season, lang) = (api.clone(), open(), words.lang());
        async move { join(api.season(title, season, lang), api.watched(entry)).await }
    });
    rsx! {
        h2 { {words.tr("Episodes")} }
        div { class: "seasons",
            for season in seasons.iter().map(|season| season.season) {
                button {
                    key: "{season}", class: if open() == season { "on" }, aria_pressed: open() == season,
                    onclick: move |_| open.set(season),
                    {words.tr("Season")} " {season}"
                }
            }
        }
        match &*loaded.read() {
            Some((Ok(episodes), watched)) => rsx! {
                for episode in episodes.iter() {
                    Row {
                        key: "{episode.season}-{episode.episode}", episode: episode.clone(),
                        seen: watched.as_ref().is_ok_and(|watched| watched.has(episode)),
                    }
                }
            },
            Some((Err(error), _)) => rsx! { p { class: "dim", {words.error(error)} } },
            None => rsx! {},
        }
    }
}

#[component]
fn Row(episode: Episode, seen: bool) -> Element {
    rsx! {
        div { class: if seen { "episode seen" } else { "episode" },
            span { class: "number", "{episode.episode}" }
            div { class: "name",
                {episode.name.clone()}
                small { {episode.air_date.clone()} }
            }
            span { class: "check", Icon { symbol: if seen { Symbol::Check } else { Symbol::Circle } } }
            Icon { symbol: Symbol::Star }
            Icon { symbol: Symbol::Rewatch }
        }
    }
}
