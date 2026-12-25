/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:43.691536
+ Revised: 	2026/12/25 02:50:43.691536
*/

//! The questions about one comment, drawn over the discussion.

use dioxus::prelude::*;
use renar_platform_api::Post;
use renar_ui_shared::use_words;

use super::rows::find;
use super::store::{Asking, Talk};
use crate::ask::Ask;
use crate::{BlockDialog, ReportDialog};

/// The dialog of `asking`.
#[component]
pub fn Asked(talk: Talk, asking: Asking) -> Element {
    let words = use_words();
    let this = asking.clone();
    let close = move |()| talk.answered(&this);
    match asking {
        Asking::Delete(comment) => rsx! {
            Ask {
                title: words.tr("Delete this comment?"), action: words.tr("Delete"),
                onyes: move |()| talk.delete(comment), onclose: close,
            }
        },
        Asking::Block { author, name } => rsx! {
            BlockDialog { user: author, username: name, onblocked: move |()| talk.reload_without(), onclose: close }
        },
        Asking::More {
            comment,
            author,
            name,
        } => rsx! { More { talk, comment, author, name, onclose: close } },
    }
}

#[component]
fn More(talk: Talk, comment: i64, author: i64, name: String, onclose: EventHandler) -> Element {
    let reported = use_memo(move || {
        let rows = talk.rows.read();
        find(rows.as_deref().unwrap_or_default(), comment).is_some_and(|row| row.reported_by_me)
    });
    rsx! {
        ReportDialog {
            post: Post::Comment(comment), reported: reported(),
            onreported: move |now| talk.report(comment, now), onclose,
            onblock: move |()| {
                talk.ask(Asking::Block { author, name: name.clone() });
                onclose.call(());
            },
        }
    }
}
