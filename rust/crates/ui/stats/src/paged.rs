/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:43.203530
+ Revised: 	2026/12/28 05:51:22.665882
*/

//! How a list that comes by the page is drawn.

use dioxus::prelude::*;
use renar_ui_shared::{Icon, Loading, MARK, Symbol, use_words};

use crate::{Failure, List, Source};

/// Distance from the end, in pixels, at which the next page is asked for.
const PRELOAD: f64 = 900.0;

/// `children`, the rows of `list`, once there are any; before that why there are none. `empty` is for a list without rows.
#[component]
pub fn Loaded<S: Source>(list: List<S>, empty: Element, children: Element) -> Element {
    let words = use_words();
    let count = list.rows.read().as_ref().map(Vec::len);
    let problem = list.problem.read().clone();
    match (count, problem) {
        (Some(0), _) => empty,
        (Some(_), _) => children,
        (None, Some(error)) => rsx! {
            Failure { text: words.error(&error), onretry: move |()| list.refresh() }
        },
        (None, None) => rsx! { Loading {} },
    }
}

/// The part of a screen that scrolls, with `list` in it: it asks for the next page when the reader nears the end.
#[component]
pub fn Scroll<S: Source>(list: List<S>, children: Element) -> Element {
    rsx! {
        main {
            class: "page stats-page",
            onscroll: move |event| {
                list.saw(&event);
                let top = event.scroll_top();
                if top + f64::from(event.client_height()) + PRELOAD > f64::from(event.scroll_height()) {
                    list.load_more();
                }
            },
            {children}
        }
    }
}

/// What stands after the last row: the next page on its way, why it didn't come, or with `says_end` that there is no more.
#[component]
pub fn Tail<S: Source>(list: List<S>, #[props(default)] says_end: bool) -> Element {
    let words = use_words();
    rsx! {
        if (list.fetching)() {
            div { class: "stats-tail", role: "status",
                span { class: "stats-turning", dangerous_inner_html: MARK }
                {words.tr("Loading more…")}
            }
        } else if list.stuck.read().is_some() {
            button { class: "stats-tail", r#type: "button", onclick: move |_| list.load_more(),
                Icon { symbol: Symbol::Refresh, size: 18 }
                span { {words.tr("Couldn't load more — tap to retry")} }
            }
        } else if says_end && !(list.more)() {
            p { class: "stats-tail", {words.tr("— End of the list —")} }
        }
    }
}
