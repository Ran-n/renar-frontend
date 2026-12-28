/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:43.637808
+ Revised: 	2026/12/28 12:51:04.353642
*/

//! The discussion under a title or an episode: a box to write in, and threads of comments that can be answered, liked,
//! reported and deleted. A comment whose author deleted their account stays for the replies it holds.

mod dialogs;
mod drafts;
mod loading;
mod order;
mod rows;
mod store;
mod tile;
mod writing;

use dioxus::prelude::*;
use renar_platform_api::{EpisodeRef, Order, Thread, TitleRef};
use renar_ui_shared::{Icon, Loading, Symbol, use_words};

use crate::failure::Failure;
use crate::home::Job;
use crate::identity::identity;
use crate::ratings::newest_rating;
use dialogs::Asked;
use store::{Talk, use_talk};
use tile::Tile;

/// What readers say about `title`, or about one of its episodes. Of `episode` only the numbers are read.
#[component]
pub fn Comments(title: TitleRef, episode: Option<EpisodeRef>) -> Element {
    let episode = episode.map(|episode| (episode.season, episode.episode));
    let thread = Thread { title, episode };
    // another thread is another discussion, built afresh: only a list tells its rows apart by key
    rsx! {
        for thread in [thread] {
            Discussion { key: "{identity(&thread)}", thread }
        }
    }
}

#[component]
fn Discussion(thread: Thread) -> Element {
    let talk = use_talk(&thread);
    use_given_ratings(&talk);
    rsx! {
        section { class: "talk",
            Writer { talk }
            Threads { talk }
            for asking in talk.asking.read().iter().cloned() {
                Asked { key: "{asking:?}", talk, asking }
            }
        }
    }
}

/// Puts what the reader rates the title as from now on, on this device, on their comments. The last rating from before
/// is in what is being loaded already, unless another device has changed it since.
fn use_given_ratings(talk: &Talk) {
    let talk = *talk;
    let mut is_first = use_hook(|| CopyValue::new(true));
    use_effect(move || {
        let newest = newest_rating(&talk.thread());
        if is_first.replace(false) {
            return;
        }
        if let Some(rated) = newest {
            talk.rate(rated.rating);
        }
    });
}

#[component]
fn Writer(talk: Talk) -> Element {
    let words = use_words();
    let writing = talk.writing;
    let round = use_memo(move || writing.round());
    let sending = use_memo(move || talk.home.is_busy(Job::Post(None)));
    let (symbol, label) = match *talk.order.read() {
        Order::OldestFirst => (Symbol::ArrowUp, "Oldest first"),
        Order::NewestFirst => (Symbol::ArrowDown, "Newest first"),
    };
    let hint = words.tr("Write a comment…");
    rsx! {
        form { class: "talk-writer",
            onsubmit: move |event| {
                event.prevent_default();
                talk.send();
            },
            for round in [round()] {
                input {
                    key: "{round}", class: "talk-box", r#type: "text", dir: "auto", placeholder: hint, aria_label: hint,
                    "enterkeyhint": "send", initial_value: writing.text(), oninput: move |event| writing.type_text(event.value()),
                }
            }
            button { class: "talk-small", r#type: "button", title: words.tr(label), aria_label: words.tr(label), onclick: move |_| talk.turn(),
                Icon { symbol, size: 18 }
            }
            // while one is on its way Enter does nothing either, and what is written stays
            button { class: "talk-send", r#type: "submit", title: words.tr("Post"), aria_label: words.tr("Post"), disabled: sending(),
                Icon { symbol: Symbol::Send, size: 18 }
            }
        }
    }
}

#[component]
fn Threads(talk: Talk) -> Element {
    let words = use_words();
    let rows = talk.rows.read();
    if let Some(problem) = &*talk.problem.read() {
        return rsx! { Failure { text: words.error(problem), onretry: move |()| talk.retry() } };
    }
    match &*rows {
        None => rsx! { Loading {} },
        Some(rows) if rows.is_empty() => {
            rsx! { p { class: "talk-none", {words.tr("No comments yet. Be the first!")} } }
        }
        Some(rows) => rsx! {
            div { class: "talk-rows",
                for row in rows {
                    Tile { key: "{row.id}", talk, comment: row.clone(), reply: false }
                }
            }
            if *talk.more.read() {
                button { class: "text", r#type: "button", onclick: move |_| talk.load_more(), {words.tr("Load more comments")} }
            }
        },
    }
}

#[cfg(test)]
mod tests;
