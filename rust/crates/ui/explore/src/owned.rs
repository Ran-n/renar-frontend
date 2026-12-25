/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.942426
+ Revised: 	2026/12/25 02:50:28.942426
*/

//! Which titles are in the reader's library, and adding more.

use std::collections::HashSet;

use dioxus::core::{Runtime, ScopeId, current_scope_id};
use dioxus::prelude::*;
use renar_model_api::Found;
use renar_model_i18n::fill;
use renar_platform_api::Api;
use renar_ui_shared::{Change, Changes, Toasts, Words};

use crate::adding;
use crate::load::is_over;

/// The library's titles, by their id in the catalog.
#[derive(Clone, Copy, PartialEq)]
pub struct Owned {
    titles: Signal<HashSet<i64>>,
    /// The ones being added.
    adding: Signal<HashSet<i64>>,
    known: CopyValue<bool>,
    /// Added while the list was on its way, so it may lack them.
    just_added: CopyValue<HashSet<i64>>,
    scope: ScopeId,
}

/// What the button on a title's card is for.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Mark {
    /// To add it.
    Addable,
    /// It is being added.
    Adding,
    /// It is there.
    Added,
}

impl Owned {
    /// Nothing known yet. Call it inside a component.
    pub fn new() -> Self {
        Self {
            titles: Signal::new(HashSet::new()),
            adding: Signal::new(HashSet::new()),
            known: CopyValue::new(false),
            just_added: CopyValue::new(HashSet::new()),
            scope: current_scope_id(),
        }
    }

    /// Where `title` is; the caller is redrawn when any title moves, so ask in a memo.
    pub fn mark(self, title: i64) -> Mark {
        if self.titles.read().contains(&title) {
            Mark::Added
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
        self.just_added.write().clear();
        match api.library_keys().await {
            Ok(keys) => {
                let titles = keys.into_iter().filter_map(|key| key.title_id);
                let mut titles: HashSet<_> = titles.collect();
                titles.extend(self.just_added.peek().iter());
                self.titles.set(titles);
                self.known.set(true);
            }
            Err(error) => tracing::warn!(%error, "couldn't ask which titles are in the library"),
        }
    }

    fn own(mut self, title: i64) {
        self.just_added.write().insert(title);
        if !self.titles.peek().contains(&title) {
            self.titles.write().insert(title);
        }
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
            let added = adding::add(&api, &found, words.lang()).await;
            let toasts = consume_context::<Toasts>();
            match added {
                Ok(entry) => {
                    self.own(found.id);
                    let text = words.tr(r#"Added "{title}" to your library"#);
                    toasts.say(fill(text, &[("title", &found.title)]));
                    consume_context::<Changes>().note(Change::Entry(Box::new(entry)));
                }
                Err(error) if is_over(&error) => {}
                Err(error) => toasts.complain(words.error(&error)),
            }
            self.adding.write().remove(&found.id);
        });
    }

    /// Follows what other screens did to the library.
    pub fn heard(mut self, change: &Change) {
        match change {
            Change::Entry(entry) => {
                if let Some(title) = entry.title_id {
                    self.own(title);
                }
            }
            // an entry's id doesn't say which title it was of
            Change::Removed(_) => {
                self.known.set(false);
                Runtime::current().spawn(self.scope, async move {
                    self.learn(&consume_context::<Api>()).await;
                });
            }
            Change::Everything => self.known.set(false),
        }
    }
}
