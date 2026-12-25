/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:32.045666
+ Revised: 	2026/12/25 10:20:09.762141
*/

//! Pieces the lists and the Library are both drawn with: the end of a list that loads by page, a failed load, and the
//! rows of a menu.

use dioxus::prelude::*;
use renar_platform_api::Page;
use renar_ui_shared::{Icon, MARK, Symbol, use_words};

/// Distance from the end, in pixels, at which the next page is asked for.
const PRELOAD: f64 = 900.0;

/// Whether a list that loads by page is scrolled far enough to ask for the next one.
#[must_use]
pub fn is_near_the_end(event: &ScrollEvent) -> bool {
    let seen = event.scroll_top() + f64::from(event.client_height());
    seen + PRELOAD > f64::from(event.scroll_height())
}

/// What comes after the last row of a list that loads by page.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum Tail {
    /// Nothing: that was all.
    #[default]
    End,
    /// Another page, not asked for yet.
    More,
    /// Another page, on its way.
    Loading,
    /// Another page, which didn't come.
    Failed,
}

impl Tail {
    /// What follows `page`, by whether the server has more.
    #[must_use]
    pub const fn after<T>(page: &Page<T>) -> Self {
        if page.more { Self::More } else { Self::End }
    }

    /// Whether scrolling on asks for a page.
    #[must_use]
    pub const fn can_load(self) -> bool {
        matches!(self, Self::More | Self::Failed)
    }
}

/// The line under the last row: loading, or a page to ask for again.
#[component]
pub fn TailRow(tail: Tail, onretry: EventHandler) -> Element {
    let words = use_words();
    match tail {
        Tail::End | Tail::More => rsx! {},
        Tail::Loading => rsx! {
            div { class: "lists-tail", role: "status",
                span { class: "lists-mark", dangerous_inner_html: MARK }
                {words.tr("Loading more…")}
            }
        },
        Tail::Failed => rsx! {
            div { class: "lists-tail",
                button { class: "lists-retry", r#type: "button", onclick: move |_| onretry.call(()),
                    Icon { symbol: Symbol::Refresh, size: 18 }
                    span { {words.tr("Couldn't load more — tap to retry")} }
                }
            }
        },
    }
}

/// What a screen shows when its load failed: `text`, already in the reader's language, and a button to try again.
#[component]
pub fn Failure(text: String, onretry: EventHandler) -> Element {
    let words = use_words();
    rsx! {
        div { class: "lists-failure", role: "alert",
            p { {text} }
            button { class: "lists-again", r#type: "button", onclick: move |_| onretry.call(()),
                Icon { symbol: Symbol::Refresh, size: 18 }
                span { {words.tr("Try again")} }
            }
        }
    }
}

/// A row of a menu; `text` is already in the reader's language.
#[component]
pub fn MenuItem(symbol: Symbol, text: String, onpick: EventHandler) -> Element {
    rsx! {
        button { r#type: "button", onclick: move |_| onpick.call(()),
            Icon { symbol }
            span { {text} }
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_platform_api::Page;

    use super::Tail;

    /// An empty page with more after it.
    fn more() -> Page<()> {
        Page {
            rows: Vec::new(),
            more: true,
        }
    }

    /// The last page.
    fn last() -> Page<()> {
        Page {
            more: false,
            ..more()
        }
    }

    #[test]
    fn a_page_is_asked_for_once_and_again_after_it_failed() {
        assert!(Tail::after(&more()).can_load());
        assert!(Tail::Failed.can_load());
        assert!(!Tail::Loading.can_load());
        assert!(!Tail::after(&last()).can_load());
    }
}
