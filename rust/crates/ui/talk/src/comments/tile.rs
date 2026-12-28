/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:43.952956
+ Revised: 	2026/12/28 12:03:42.464291
*/

//! One comment, with what can be done to it and the replies under it.

use dioxus::prelude::*;
use renar_model_api::Comment;
use renar_model_i18n::fill;
use renar_ui_shared::{Icon, Symbol, said_of, use_words};

use super::store::{Asking, Talk};
use crate::author::{Author, Face, Name};
use crate::home::Job;
use crate::reactions::Reactions;
use crate::share::{Said, Share, ShareCard};
use crate::small::{SmallButton, written_on};

/// The comment and, when they are open, its replies, each a tile of its own. A `reply` hangs off a line at its side.
#[component]
pub fn Tile(talk: Talk, comment: Comment, reply: bool) -> Element {
    let words = use_words();
    let author = Author::from(&comment);
    rsx! {
        article { class: if reply { "talk-tile reply" } else { "talk-tile" },
            if comment.user_id.is_some() {
                Face { author }
            } else {
                span { class: "talk-face gone", Icon { symbol: Symbol::PersonOff, size: 16 } }
            }
            div { class: "talk-body",
                if comment.user_id.is_some() {
                    Message { talk, comment: comment.clone() }
                } else {
                    p { class: "talk-gone", {words.tr("Deleted comment")} }
                }
                if !comment.replies.is_empty() {
                    Replies { talk, of: comment.id, replies: comment.replies }
                }
            }
        }
    }
}

/// Who wrote it, the words, and the buttons under them.
#[component]
fn Message(talk: Talk, comment: Comment) -> Element {
    let words = use_words();
    let (id, name) = (comment.id, comment.username.clone().unwrap_or_default());
    let is_answered = use_memo(move || talk.writing.reply(id).is_some());
    rsx! {
        div { class: "talk-head",
            Name { author: Author::from(&comment) }
            span { class: "talk-when", {written_on(comment.created_at, words)} }
        }
        p { class: "talk-text", dir: "auto", {comment.text.clone()} }
        div { class: "talk-actions",
            Reactions { home: talk.home, post: id, of: name.clone(), tally: (&comment).into(), onpress: move |press| talk.react(id, press) }
            button {
                class: "talk-reply", r#type: "button", aria_label: said_of(words.tr("Reply"), &name),
                aria_expanded: is_answered(), onclick: move |_| talk.writing.toggle_reply(id),
                Icon { symbol: Symbol::Reply, size: 15 }
                {words.tr("Reply")}
            }
            span { class: "talk-space" }
            Rest { talk, comment }
        }
        if is_answered() {
            Answer { talk, to: id }
        }
    }
}

/// Sharing it, and deleting one's own or the menu of somebody else's.
#[component]
fn Rest(talk: Talk, comment: Comment) -> Element {
    let (id, mine, reported) = (comment.id, comment.mine, comment.reported_by_me);
    let author = comment.user_id.unwrap_or_default();
    let name = comment.username.clone().unwrap_or_else(|| "?".to_owned());
    let card = ShareCard {
        under: talk.thread(),
        said: Said::Comment(Box::new(comment)),
    };
    rsx! {
        Share { card }
        if mine {
            SmallButton { symbol: Symbol::Delete, label: "Delete", of: name, bad: true, onclick: move |()| talk.ask(Asking::Delete(id)) }
        } else {
            SmallButton {
                symbol: Symbol::More, label: "More options", of: name.clone(), bad: reported,
                onclick: move |()| talk.ask(Asking::More { comment: id, author, name: name.clone() }),
            }
        }
    }
}

/// The box a reply is written in.
#[component]
fn Answer(talk: Talk, to: i64) -> Element {
    let words = use_words();
    let start = use_hook(|| talk.writing.reply(to).unwrap_or_default());
    // one the reader just opened takes the cursor; one taken up from an earlier screen doesn't steal it
    let is_new = use_hook(|| start.is_empty());
    let hint = words.tr("Write a reply…");
    let sending = use_memo(move || talk.home.is_busy(Job::Post(Some(to))));
    rsx! {
        form { class: "talk-writer",
            onsubmit: move |event| {
                event.prevent_default();
                talk.send_reply(to);
            },
            input {
                class: "talk-box", r#type: "text", dir: "auto", placeholder: hint, aria_label: hint, "enterkeyhint": "send", initial_value: start,
                oninput: move |event| talk.writing.type_reply(to, event.value()),
                onmounted: move |field| async move {
                    if is_new {
                        // a field that can't take the cursor still works
                        drop(field.set_focus(true).await);
                    }
                },
            }
            SmallButton { symbol: Symbol::Send, label: "Post", disabled: sending(), onclick: move |()| talk.send_reply(to) }
        }
    }
}

/// The line that shows and hides the replies, and the replies.
#[component]
fn Replies(talk: Talk, of: i64, replies: Vec<Comment>) -> Element {
    let words = use_words();
    let is_open = use_memo(move || talk.writing.is_open(of));
    let mut pressed = use_signal(|| false);
    let count = replies.len().to_string();
    let label = match (is_open(), replies.len()) {
        (true, _) => words.tr("Hide replies").to_owned(),
        (false, 1) => words.tr("1 reply").to_owned(),
        (false, _) => fill(words.tr("{n} replies"), &[("n", &count)]),
    };
    rsx! {
        button {
            class: "talk-more", r#type: "button", aria_expanded: is_open(),
            onclick: move |_| {
                pressed.set(true);
                talk.writing.toggle_open(of);
            },
            Icon { symbol: if is_open() { Symbol::Down } else { Symbol::Chevron }, size: 16 }
            {label}
        }
        if is_open() {
            div {
                onmounted: move |block| async move {
                    if pressed() {
                        // replies that can't be brought into view are still there
                        drop(block.scroll_to_with_options(into_view()).await);
                    }
                },
                for reply in replies {
                    Tile { key: "{reply.id}", talk, comment: reply, reply: true }
                }
            }
        }
    }
}

/// As little as it takes to see them.
const fn into_view() -> ScrollToOptions {
    ScrollToOptions {
        behavior: ScrollBehavior::Smooth,
        vertical: ScrollLogicalPosition::Nearest,
        horizontal: ScrollLogicalPosition::Nearest,
    }
}
