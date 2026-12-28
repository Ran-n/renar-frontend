/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:48.146526
+ Revised: 	2026/12/28 07:30:18.701414
*/

//! The platforms to choose from: a search over those used before, the streaming services in the server's order, and what
//! is no streaming service.

use dioxus::prelude::*;
use renar_model_api::StreamingProvider;
use renar_ui_shared::{Icon, Loading, Symbol, use_words};

use super::Choosing;
use super::known::{Known, used};
use super::marks::ServiceMark;
use super::services::{Order, name};

/// Two rows at first; each "Show more" adds six.
const FIRST: usize = 8;
const MORE: usize = 24;

#[component]
pub fn Platforms(choosing: Choosing) -> Element {
    let words = use_words();
    let known = use_root_context(Known::default);
    let mut search = use_signal(String::new);
    let mut limit = use_signal(|| FIRST);
    let failed = use_signal(|| false);
    // settled when the choices open, so a press moves no tile
    let first = use_hook(|| {
        let chosen = choosing.shown.peek().provider;
        let used = used().into_iter().filter(|id| Some(*id) != chosen);
        chosen.into_iter().chain(used).collect::<Vec<_>>()
    });
    let load = use_callback(move |()| {
        let (known, mut failed, mut services) = (known.clone(), failed, choosing.services);
        failed.set(false);
        spawn(async move {
            match known.ask().await {
                Ok(came) => services.set(Some(came)),
                Err(error) => failed.set(!renar_ui_auth::ended(&error)),
            }
        });
    });
    use_hook(|| {
        if choosing.services.peek().is_none() {
            load.call(());
        }
    });
    rsx! {
        div { class: "watch-search",
            h3 { {words.tr("Platform")} }
            label {
                Icon { symbol: Symbol::Search, size: 18 }
                input { r#type: "text", dir: "auto", placeholder: words.tr("Search platforms"), aria_label: words.tr("Search platforms"),
                    autocomplete: "off", spellcheck: "false", initial_value: "",
                    oninput: move |event| {
                        search.set(event.value());
                        limit.set(FIRST);
                    },
                }
            }
        }
        if choosing.services.read().is_some() {
            Found { choosing, first, search, limit: limit(), onmore: move |()| limit += MORE }
        } else if failed() {
            div { class: "watch-failed",
                p { class: "problem", role: "alert", {words.tr("Could not load the services")} }
                button { class: "tonal", r#type: "button", onclick: move |_| load.call(()), {words.tr("Try again")} }
            }
        } else {
            Loading {}
        }
    }
}

#[component]
fn Found(
    choosing: Choosing,
    first: Vec<i64>,
    search: Signal<String>,
    limit: usize,
    onmore: EventHandler,
) -> Element {
    let words = use_words();
    let services = (choosing.services)().unwrap_or_default();
    let order = Order {
        services: &services,
        first: &first,
        chosen: choosing.shown.read().provider,
    };
    let shelf = order.shelf(&search.read(), words);
    if shelf.listed.is_empty() && shelf.own.is_empty() {
        return rsx! { p { class: "dim", {words.tr("No matches found")} } };
    }
    let more = shelf.listed.len() > limit;
    rsx! {
        Tiles { choosing, services: shelf.listed.into_iter().take(limit).collect::<Vec<_>>() }
        if more {
            button { class: "text", r#type: "button", onclick: move |_| onmore.call(()), {words.tr("Show more")} }
        }
        Tiles { choosing, services: shelf.own }
    }
}

#[component]
fn Tiles(choosing: Choosing, services: Vec<StreamingProvider>) -> Element {
    let words = use_words();
    let chosen = choosing.shown.read().provider;
    rsx! {
        div { class: "watch-platforms",
            for service in services {
                Tile { key: "{service.id}", name: name(&service, words), chosen: chosen == Some(service.id), choosing, service }
            }
        }
    }
}

#[component]
fn Tile(choosing: Choosing, service: StreamingProvider, name: String, chosen: bool) -> Element {
    let id = service.id;
    rsx! {
        button { class: "watch-tile", r#type: "button", title: "{name}", aria_pressed: chosen,
            onclick: move |_| choosing.pick_platform(id),
            ServiceMark { service, size: 36 }
            span { {name.clone()} }
        }
    }
}
