/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:48.700674
+ Revised: 	2026/12/28 07:30:13.914714
*/

//! The library: a shelf of posters, filtered by kind, status, favourites and a search.

mod act;
mod ask;
mod filters;
mod kept;
mod label;
mod manner;
mod menu;
mod next;
mod rows;
mod rules;
mod search;
mod shelf;
mod store;

use dioxus::prelude::*;
use renar_model_api::{Entry, Kind};
use renar_platform_api::LibraryFilter;
use renar_ui_lists::Failure;
use renar_ui_shared::{
    Account, Icon, IconButton, Loading, MARK, Nav, Screen, Symbol, use_changes, use_return,
    use_words,
};

use filters::{Chips, SearchBox, Tabs};
pub use kept::{DEFAULT_PAGE_SIZE, PAGE_SIZES, page_size, save_page_size};
use manner::use_manner_provider;
use menu::Question;
pub use next::{is_caught_up, mark_next_episode};
use shelf::Shelf;
pub use store::Library;

/// The library's part of the stylesheet.
pub const STYLES: &str = include_str!("styles.css");

/// A search to go on with in Explore.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Wanted {
    /// What was searched for.
    pub search: String,
    /// The kind the shelf was showing; `None` for all.
    pub kind: Option<Kind>,
}

/// What the library asks of other screens.
#[derive(Clone, Copy, PartialEq)]
struct Beyond {
    nav: Nav,
    onshare: Option<EventHandler<Entry>>,
    onexplore: Option<EventHandler<Wanted>>,
}

impl Beyond {
    fn explore(self, wanted: Wanted) {
        match self.onexplore {
            Some(onexplore) => onexplore.call(wanted),
            None => self.nav.go(Screen::Explore),
        }
    }
}

/// The library screen, without the tab bar under it.
#[component]
pub fn LibraryScreen(
    /// Shares a title; without it the menu doesn't offer to.
    onshare: Option<EventHandler<Entry>>,
    /// Opens Explore with a search; without it Explore opens as it was.
    onexplore: Option<EventHandler<Wanted>>,
) -> Element {
    let library = use_context::<Library>();
    let account = use_context::<Account>();
    let nav = use_context::<Nav>();
    let words = use_words();
    use_context_provider(|| Beyond {
        nav,
        onshare,
        onexplore,
    });
    use_manner_provider();
    use_hook(|| library.open());
    use_effect(move || library.follow(account.user().as_ref(), words.lang()));
    use_changes(move |change| library.heard(change));
    use_return(Screen::Library, move || library.returned());
    rsx! {
        Header {}
        SearchBox {}
        Tabs {}
        Chips {}
        Body {}
        Question {}
    }
}

#[component]
fn Header() -> Element {
    let library = use_context::<Library>();
    let nav = use_context::<Nav>();
    let words = use_words();
    let favorites = library.filter.read().favorites;
    let unread = *library.unread.read();
    rsx! {
        header { class: "bar",
            button {
                class: "library-home", r#type: "button", aria_label: words.tr("Home"),
                onclick: move |_| nav.go(Screen::Home), dangerous_inner_html: MARK,
            }
            h1 { "Renar" }
            span { class: if unread > 0 { "library-bell library-rings" } else { "library-bell" },
                IconButton {
                    symbol: if unread > 0 { Symbol::BellRinging } else { Symbol::Bell },
                    label: "Notifications", onclick: move |_| nav.go(Screen::Notifications),
                }
                if unread > 0 {
                    span { class: "library-count", "{unread}" }
                }
            }
            span { class: if favorites { "library-liked" },
                IconButton {
                    symbol: if favorites { Symbol::Heart } else { Symbol::HeartOutline }, label: "Show favorites only",
                    pressed: favorites,
                    onclick: move |_| library.change(|filter| filter.favorites = !filter.favorites),
                }
            }
        }
    }
}

#[component]
fn Body() -> Element {
    let words = use_words();
    let library = use_context::<Library>();
    let nothing = library.rows.read().as_ref().map(Vec::is_empty);
    let searches = !library.filter.read().search.is_empty();
    let shelf = *library.shelf.read();
    match (nothing, &*library.problem.read()) {
        (Some(true), _) if !searches => rsx! { Nothing {} },
        // another filter is another shelf, which starts at its top
        (Some(_), _) => rsx! {
            for shelf in [shelf] {
                Shelf { key: "{shelf}" }
            }
        },
        (None, Some(problem)) => rsx! {
            div { class: "library-problem",
                Failure { text: words.error(problem), onretry: move |()| library.refresh() }
            }
        },
        (None, None) => rsx! { Loading {} },
    }
}

/// The library has nothing to show: because of the filters, or because nothing was saved yet.
#[component]
fn Nothing() -> Element {
    let words = use_words();
    let library = use_context::<Library>();
    let nav = use_context::<Nav>();
    if *library.filter.read() != LibraryFilter::default() {
        return rsx! {
            div { class: "message",
                Icon { symbol: Symbol::FilterOff, size: 48 }
                strong { {words.tr("No matches for this filter")} }
                span { {words.tr("Try a different tab, or clear the filters to see your whole library.")} }
                button { class: "tonal library-act", r#type: "button", onclick: move |_| library.clear_filters(),
                    Icon { symbol: Symbol::FilterOff, size: 18 }
                    span { {words.tr("Clear filters")} }
                }
            }
        };
    }
    rsx! {
        div { class: "message",
            Icon { symbol: Symbol::LibraryOutline, size: 48 }
            strong { {words.tr("Your library is empty")} }
            span { {words.tr("Explore to find movies and shows to track.")} }
            button { class: "tonal library-act", r#type: "button", onclick: move |_| nav.go(Screen::Explore),
                Icon { symbol: Symbol::World, size: 18 }
                span { {words.tr("Explore")} }
            }
        }
    }
}
