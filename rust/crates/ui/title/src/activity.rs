/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:14.040335
+ Revised: 	2026/12/25 01:41:28.074456
*/

//! What readers say about a title.

use dioxus::prelude::*;
use renar_platform_api::{Api, Thread, TitleRef};
use renar_ui_shared::use_words;

/// The newest comments.
#[component]
pub fn Comments(title: TitleRef) -> Element {
    let words = use_words();
    let api = use_context::<Api>();
    let comments = use_resource(move || {
        let api = api.clone();
        let thread = Thread {
            title: title.clone(),
            episode: None,
        };
        async move { api.comments(&thread, 0).await.map(|page| page.rows) }
    });
    rsx! {
        h2 { {words.tr("Comments")} }
        match &*comments.read() {
            Some(Ok(comments)) if comments.is_empty() => rsx! { p { class: "dim", {words.tr("No comments yet — be the first!")} } },
            Some(Ok(comments)) => rsx! {
                for comment in comments.iter() {
                    article { class: "comment", key: "{comment.id}",
                        strong { {comment.username.clone().unwrap_or_else(|| words.tr("Deleted comment").to_owned())} }
                        p { {comment.text.clone()} }
                        small { class: "dim", "\u{2191} {comment.likes}  \u{2193} {comment.dislikes}" }
                    }
                }
            },
            Some(Err(error)) => rsx! { p { class: "dim", {words.error(error)} } },
            None => rsx! {},
        }
    }
}
