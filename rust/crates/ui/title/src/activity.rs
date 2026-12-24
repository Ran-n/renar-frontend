/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:14.040335
+ Revised: 	2026/12/24 09:41:14.040335
*/

//! What readers say about a title.

use dioxus::prelude::*;
use renar_model_library::Kind;
use renar_platform_api::Api;

/// The newest comments.
#[component]
pub fn Comments(kind: Kind, title: i64) -> Element {
    let api = use_context::<Api>();
    let comments = use_resource(move || {
        let api = api.clone();
        async move { api.comments(kind, title).await }
    });
    rsx! {
        h2 { "Comments" }
        match &*comments.read() {
            Some(Ok(comments)) if comments.is_empty() => rsx! { p { class: "dim", "No comments yet" } },
            Some(Ok(comments)) => rsx! {
                for comment in comments.iter() {
                    article { class: "comment", key: "{comment.id}",
                        strong { {comment.username.clone().unwrap_or_else(|| "Deleted account".to_owned())} }
                        p { {comment.text.clone()} }
                        small { class: "dim", "{comment.likes} likes \u{b7} {comment.dislikes} dislikes" }
                    }
                }
            },
            Some(Err(error)) => rsx! { p { class: "dim", "{error}" } },
            None => rsx! {},
        }
    }
}
