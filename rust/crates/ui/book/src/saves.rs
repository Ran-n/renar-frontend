/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.493157
+ Revised: 	2026/12/25 02:50:27.493157
*/

//! Saving one setting of the reader's entry, so that the last choice is the one that stays.

use dioxus::prelude::*;
use renar_model_api::{Entry, EntryChange};
use renar_platform_api::ApiError;
use renar_ui_home::newest::Newest;
use renar_ui_talk::{Home, save_entry, use_home};

use crate::store::Book;

/// The choices of one setting. A choice made while another is on its way is sent after it.
pub struct Saves<T: 'static> {
    book: Book,
    newest: Signal<Newest<T>>,
    saving: Signal<bool>,
    home: Home,
}

// derived, they would ask the same of `T`
impl<T: 'static> Clone for Saves<T> {
    fn clone(&self) -> Self {
        *self
    }
}
impl<T: 'static> Copy for Saves<T> {}

/// The choices of the setting that `read` finds in an entry; `first` while there is no entry.
pub fn use_saves<T>(book: Book, first: T, read: impl Fn(&Entry) -> T + 'static) -> Saves<T>
where
    T: Clone + PartialEq + 'static,
{
    let mut newest = use_signal(|| {
        let entry = book.entry.peek();
        Newest::new(entry.as_ref().map_or(first, &read))
    });
    use_effect(move || {
        if let Some(entry) = &*book.entry.read() {
            newest.write().reset_to(read(entry));
        }
    });
    Saves {
        book,
        newest,
        saving: use_signal(|| false),
        home: use_home(),
    }
}

impl<T: Clone + PartialEq + 'static> Saves<T> {
    /// The newest choice, saved or not; the caller is redrawn when it changes.
    pub fn value(self) -> T {
        self.newest.read().value().clone()
    }

    /// Whether a choice is on its way; the caller is redrawn when it changes.
    pub fn is_saving(self) -> bool {
        *self.saving.read()
    }

    /// Saves `value`, which `write` puts in a change of the entry. `onsaved` runs once the newest choice is saved, and
    /// `onfailed` for each that isn't.
    pub fn choose(
        mut self,
        value: T,
        write: impl Fn(T) -> EntryChange + 'static,
        onsaved: impl Fn() + 'static,
        onfailed: impl Fn(&ApiError) + 'static,
    ) {
        let Some(entry) = self.book.entry_id() else {
            return;
        };
        let first = self.newest.write().choose(value);
        let Some(mut sent) = first else { return };
        self.saving.set(true);
        self.home.run(async move {
            loop {
                let answer = save_entry(entry, write(sent.value.clone())).await;
                let heard = self.newest.write().answered(&sent, &answer);
                match answer {
                    Ok(entry) => {
                        self.book.take(entry);
                        if heard.newest {
                            onsaved();
                        }
                    }
                    Err(error) => onfailed(&error),
                }
                let Some(next) = heard.next else { break };
                sent = next;
            }
            self.saving.set(false);
        });
    }
}
