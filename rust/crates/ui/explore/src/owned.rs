/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.942426
+ Revised: 	2026/12/26 19:40:37.511878
*/

//! Which titles are in the reader's library, adding more, and taking them out.

use std::collections::HashSet;

use dioxus::core::{Runtime, ScopeId, current_scope_id};
use dioxus::prelude::*;
use renar_model_api::Found;
use renar_model_i18n::fill;
use renar_platform_api::{Api, ApiError};
use renar_ui_shared::{Change, Changes, Toasts, Words, remove_from_library};

use crate::adding;
use crate::held::{Held, Titles, Told};
use crate::load::is_over;

/// The library's titles, by their id in the catalog.
#[derive(Clone, Copy, PartialEq)]
pub struct Owned {
    titles: Signal<Titles>,
    /// The ones being added.
    adding: Signal<HashSet<i64>>,
    known: CopyValue<bool>,
    /// Counts the times the list went out of date: one asked for before the last of them doesn't settle anything.
    round: CopyValue<u32>,
    /// What was told while the list was on its way, so it may lack it.
    told: CopyValue<Vec<Told>>,
    scope: ScopeId,
}

/// What the button on a title's card is for.
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Mark {
    /// To add it.
    Addable,
    /// It is being added.
    Adding,
    /// It is there: to take it out.
    Added(Held),
}

impl Owned {
    /// Nothing known yet. Call it inside a component.
    pub fn new() -> Self {
        Self {
            titles: Signal::new(Titles::default()),
            adding: Signal::new(HashSet::new()),
            known: CopyValue::new(false),
            round: CopyValue::new(0),
            told: CopyValue::new(Vec::new()),
            scope: current_scope_id(),
        }
    }

    /// Where `title` is; the caller is redrawn when any title moves, so ask in a memo.
    pub fn mark(self, title: i64) -> Mark {
        if let Some(held) = self.titles.read().get(title) {
            Mark::Added(held)
        } else if self.adding.read().contains(&title) {
            Mark::Adding
        } else {
            Mark::Addable
        }
    }

    /// Asks for the list, once: after that every change is told.
    pub async fn learn(mut self, api: &Api) {
        if *self.known.peek() {
            return;
        }
        self.told.write().clear();
        let round = *self.round.peek();
        match api.library_keys().await {
            Ok(keys) => {
                let mut titles = Titles::from(keys);
                for told in self.told.peek().iter() {
                    titles.take(told);
                }
                if *self.titles.peek() != titles {
                    self.titles.set(titles);
                }
                if *self.round.peek() == round {
                    self.known.set(true);
                }
            }
            Err(error) => tracing::warn!(%error, "couldn't ask which titles are in the library"),
        }
    }

    fn learn_soon(self) {
        Runtime::current().spawn(self.scope, async move {
            self.learn(&consume_context::<Api>()).await;
        });
    }

    fn take(mut self, told: Told) {
        let mut titles = self.titles.peek().clone();
        if titles.take(&told) {
            self.titles.set(titles);
        }
        self.told.write().push(told);
    }

    fn forget_the_list(mut self) {
        *self.round.write() += 1;
        self.known.set(false);
    }

    /// Adds `found` to the library; a second press while it is on its way does nothing.
    pub fn add(mut self, found: Found) {
        if self.adding.peek().contains(&found.id) {
            return;
        }
        self.adding.write().insert(found.id);
        // the card can be gone before the answer comes; the screen isn't
        Runtime::current().spawn(self.scope, async move {
            let (api, words) = (consume_context::<Api>(), consume_context::<Words>());
            match adding::add(&api, &found, words.lang()).await {
                Ok(entry) => {
                    self.take(Told::Put(found.id, Held::from(&entry)));
                    let text = words.tr(r#"Added "{title}" to your library"#);
                    let text = fill(text, &[("title", &found.title)]);
                    consume_context::<Toasts>().say(text);
                    consume_context::<Changes>().note(Change::Entry(Box::new(entry)));
                }
                Err(error) => complain(&error),
            }
            self.adding.write().remove(&found.id);
        });
    }

    /// Takes the title of `entry` out of the library.
    pub fn remove(self, entry: i64) {
        Runtime::current().spawn(self.scope, async move {
            if let Err(error) = remove_from_library(entry).await {
                complain(&error);
            }
        });
    }

    /// Follows what this screen and the others did to the library.
    pub fn heard(self, change: &Change) {
        match change {
            Change::Entry(entry) => {
                if let Some(title) = entry.title_id {
                    self.take(Told::Put(title, Held::from(&**entry)));
                }
            }
            Change::Removed(entry) => {
                let is_here = self.titles.peek().has(*entry);
                self.take(Told::Gone(*entry));
                // an older server's list doesn't say which title the entry was of
                if !is_here {
                    self.forget_the_list();
                    self.learn_soon();
                }
            }
            Change::Everything => self.forget_the_list(),
        }
    }
}

fn complain(error: &ApiError) {
    if !is_over(error) {
        let words = consume_context::<Words>();
        consume_context::<Toasts>().complain(words.error(error));
    }
}
