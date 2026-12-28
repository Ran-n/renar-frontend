/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:35.083397
+ Revised: 	2026/12/28 07:30:15.658294
*/

//! Finding people by name.

use dioxus::prelude::*;
use renar_model_api::PublicUser;
use renar_platform_api::Api;
use renar_ui_shared::{Icon, IconButton, Loading, Symbol, use_words};
use renar_ui_watch::complain;

use crate::follow::Follows;
use crate::person_row::PersonRow;

/// A search: what is typed, and what the last one found. It outlives the tab it is on.
#[derive(Clone, Copy, PartialEq)]
pub struct Find {
    typed: Signal<String>,
    /// What was last asked for; empty before the first search.
    asked: Signal<String>,
    found: Signal<Option<Vec<PublicUser>>>,
    searching: Signal<bool>,
    /// Counts searches: the newest wins.
    turn: Signal<u64>,
}

impl Find {
    /// Nothing asked yet. Call it inside a component.
    pub fn new() -> Self {
        Self {
            typed: Signal::new(String::new()),
            asked: Signal::new(String::new()),
            found: Signal::new(None),
            searching: Signal::new(false),
            turn: Signal::new(0),
        }
    }

    /// Looks for what is typed.
    fn search(mut self) {
        let typed = self.typed.peek().trim().to_owned();
        if typed.is_empty() {
            return;
        }
        self.asked.set(typed);
        self.found.set(None);
        self.searching.set(true);
        self.ask();
    }

    /// Asks for the same again. What was found stays on screen until the answer comes.
    pub fn again(self) {
        if !self.asked.peek().is_empty() {
            self.ask();
        }
    }

    fn ask(mut self) {
        let turn = *self.turn.peek() + 1;
        self.turn.set(turn);
        let asked = self.asked.peek().clone();
        spawn(async move {
            let answer = consume_context::<Api>().search_users(&asked).await;
            if *self.turn.peek() != turn {
                return;
            }
            self.searching.set(false);
            match answer {
                Ok(found) => self.found.set(Some(found)),
                Err(error) => complain(&error, None),
            }
        });
    }

    /// Shows that the reader follows the person with this id now, or doesn't any more, and asks again.
    fn followed(mut self, id: i64, follows: Follows) {
        if let Some(found) = self.found.write().as_mut() {
            let of_them = found.iter_mut().filter(|user| user.id == id);
            of_them.for_each(|user| user.is_following = follows.into());
        }
        self.again();
    }
}

/// The search and what it found.
#[component]
pub fn FindPeople(find: Find) -> Element {
    let words = use_words();
    let mut typed = find.typed;
    rsx! {
        form { class: "search social-search", role: "search",
            onsubmit: move |event| {
                event.prevent_default();
                find.search();
            },
            label {
                Icon { symbol: Symbol::Search, size: 20 }
                input { r#type: "text", dir: "auto", enterkeyhint: "search", autocomplete: "off", value: "{typed}",
                    placeholder: words.tr("Find people"), aria_label: words.tr("Find people"),
                    oninput: move |event| typed.set(event.value()),
                }
            }
            IconButton { symbol: Symbol::Search, label: "Search", onclick: move |_| find.search() }
        }
        main { class: "page stats-page", Found { find } }
    }
}

#[component]
fn Found(find: Find) -> Element {
    let words = use_words();
    let found = find.found.read().clone();
    if (find.searching)() {
        return rsx! { Loading {} };
    }
    match found {
        None => rsx! {},
        Some(found) if found.is_empty() => rsx! {
            p { role: "status", {words.tr("No users found")} }
        },
        Some(found) => rsx! {
            div {
                for user in found {
                    PersonRow { key: "{user.id}", user: user.clone(),
                        ondone: move |follows: Follows| find.followed(user.id, follows),
                    }
                }
            }
        },
    }
}
