/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.162287
+ Revised: 	2026/12/25 02:50:28.162287
*/

//! Where the file is from.

use base64::Engine;
use base64::engine::general_purpose::STANDARD;
use dioxus::prelude::*;
use renar_ui_profile::Retry;
use renar_ui_shared::{Icon, Loading, MARK, Symbol, use_words};

use super::job::Job;
use super::state::Offered;

/// TV Time's own mark, only to say which app is meant. "Logo TV Time" by Vegetapple, Wikimedia Commons, CC BY-SA 4.0.
const TV_TIME: &[u8] = include_bytes!("../art/tvtime.png");

/// A card for each app the server can read.
#[component]
pub fn Sources(job: Job) -> Element {
    let words = use_words();
    let chosen = (job.chosen)();
    rsx! {
        fieldset { class: "data-sources",
            legend { {words.tr("Source")} }
            match (job.offered)() {
                Offered::Waiting => rsx! { Loading {} },
                Offered::Failed(why) => rsx! { Retry { text: why, onretry: move |()| job.load() } },
                Offered::Ready(sources) => rsx! {
                    for source in sources {
                        Card { key: "{source.kind}", selected: chosen.as_ref() == Some(&source.kind), kind: source.kind,
                            label: source.label, onpick: move |kind: String| job.choose(kind),
                        }
                    }
                },
            }
        }
    }
}

#[component]
fn Card(kind: String, label: String, selected: bool, onpick: EventHandler<String>) -> Element {
    let picked = kind.clone();
    rsx! {
        button { class: if selected { "data-source data-on" } else { "data-source" }, r#type: "button",
            aria_pressed: selected, onclick: move |_| onpick.call(picked.clone()),
            Brand { kind }
            span { {label} }
        }
    }
}

#[component]
fn Brand(kind: String) -> Element {
    match kind.as_str() {
        "renar" => rsx! { span { class: "data-brand data-renar", dangerous_inner_html: MARK } },
        "tvtime" => rsx! { TvTime {} },
        _ => rsx! {
            span { class: "data-brand data-emblem", Icon { symbol: Symbol::Upload, size: 30 } }
        },
    }
}

#[component]
fn TvTime() -> Element {
    let address = use_hook(|| format!("data:image/png;base64,{}", STANDARD.encode(TV_TIME)));
    rsx! { span { class: "data-brand data-tvtime", img { src: address, alt: "" } } }
}
