/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.235919
+ Revised: 	2026/12/28 08:39:25.641665
*/

//! The bar on top: back, the title's name, and what can be done with it as a whole.

use dioxus::prelude::*;
use renar_model_api::{Entry, EntryChange};
use renar_platform_api::Api;
use renar_ui_shared::{IconButton, Nav, Symbol};

use crate::asks::Ask;
use crate::page::{Job, Page, use_this_page};

/// Letters that fit on one line beside three buttons, on a narrow phone at the bar's own size.
const SHORT: usize = 14;

/// The name in the bar: a longer one is smaller, on two lines.
#[component]
pub fn BarName(name: String) -> Element {
    let long = name.chars().count() > SHORT;
    rsx! { h1 { class: if long { "title-long" }, dir: "auto", {name} } }
}

/// A button that opens the share sheet. It is dim while what goes in it is on its way.
#[component]
pub fn ShareButton(
    label: &'static str,
    #[props(default)] disabled: bool,
    onshare: EventHandler,
) -> Element {
    let page = use_this_page();
    rsx! {
        span { class: "title-share", aria_busy: page.is_busy(Job::Share),
            IconButton { symbol: Symbol::Share, label, disabled, onclick: move |_| onshare.call(()) }
        }
    }
}

/// The bar of a title's page.
#[component]
pub fn Bar() -> Element {
    let nav = use_context::<Nav>();
    let page = use_this_page();
    let favourite = page.entry.read().as_ref().map(|entry| entry.is_favorite);
    rsx! {
        header { class: "bar",
            IconButton { symbol: Symbol::Back, label: "Back", onclick: move |_| nav.back() }
            BarName { name: page.shown_name() }
            IconButton { symbol: Symbol::ListAdd, label: "Add to list", onclick: move |_| page.open(Ask::List) }
            ShareButton { label: "Share", onshare: move |()| page.share() }
            if let Some(favourite) = favourite {
                Favourite { favourite }
            }
        }
    }
}

#[component]
fn Favourite(favourite: bool) -> Element {
    let page = use_this_page();
    let change = EntryChange {
        is_favorite: Some(Some(!favourite)),
        ..EntryChange::default()
    };
    rsx! {
        span { class: if favourite { "title-loved" },
            IconButton {
                symbol: if favourite { Symbol::Heart } else { Symbol::HeartOutline }, label: "Favorite",
                pressed: favourite,
                onclick: move |_| {
                    let change = change.clone();
                    page.once(Job::Favourite, async move { page.change_entry(change).await; });
                },
            }
        }
    }
}

impl Page {
    /// Changes the entry's own fields. Answers whether it was saved.
    pub async fn change_entry(mut self, change: EntryChange) -> bool {
        let write = move |api: Api, entry| async move { api.change_entry(entry, &change).await };
        let changed: Option<Entry> = self.send(write).await;
        let done = changed.is_some();
        if done {
            self.entry.set(changed);
        }
        done
    }
}
