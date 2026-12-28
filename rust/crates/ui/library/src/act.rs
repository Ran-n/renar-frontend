/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:30.606249
+ Revised: 	2026/12/28 12:19:21.156394
*/

//! What the reader does to a title from the shelf, and what other screens did to one.

use dioxus::prelude::*;
use renar_model_api::{Entry, EntryChange, Status};
use renar_platform_api::{Api, ApiError};
use renar_ui_home::next_episode::{is_caught_up, mark_next};
use renar_ui_lists::is_over;
use renar_ui_shared::{Change, Toasts, Words, remove_from_library, write_entry};

use crate::Library;
use crate::rows::{Put, Row, put};

/// How to take back a change that was shown before the server had it.
struct Undo {
    before: Row,
    at: usize,
    /// The load it was shown on: a newer one has the server's word already.
    load: u64,
}

impl Library {
    /// Takes over a change made on any screen, this one's own included.
    pub fn heard(self, change: Change) {
        match change {
            Change::Entry(entry) => self.take(&Row::from(*entry)),
            Change::Removed(id) => self.forget(id),
            Change::Everything => self.load_when_open(),
        }
    }

    fn take(mut self, row: &Row) {
        for (filter, rows) in self.seen.write().iter_mut() {
            put(rows, row, filter);
        }
        // an answer still on its way may have been written before the change
        if self.place(row) == Put::Unplaced || self.loading.cloned() {
            self.load_when_open();
        }
    }

    /// Shows `row` as it is now.
    fn place(mut self, row: &Row) -> Put {
        let Some(mut rows) = self.rows.peek().clone() else {
            return Put::Same;
        };
        let done = put(&mut rows, row, &self.filter.peek());
        if matches!(done, Put::Changed | Put::Left) {
            self.rows.set(Some(rows));
        }
        if done == Put::Left {
            self.ask_from_the_end();
        }
        done
    }

    fn forget(mut self, id: i64) {
        for (_, rows) in self.seen.write().iter_mut() {
            rows.retain(|row| row.id != id);
        }
        if self.position(id).is_some() {
            let mut rows = self.rows.write();
            rows.iter_mut()
                .for_each(|rows| rows.retain(|row| row.id != id));
            drop(rows);
            self.ask_from_the_end();
        }
        if self.loading.cloned() {
            self.load_when_open();
        }
    }

    /// Gives a title another status, at once; it is as before when the server refuses.
    pub(crate) fn set_status(self, row: &Row, status: Status) {
        let change = EntryChange {
            status: Some(Some(status)),
            ..EntryChange::default()
        };
        let guess = Entry {
            status,
            ..Entry::clone(row)
        };
        let undo = self.position(row.id).map(|at| Undo {
            before: row.clone(),
            at,
            load: self.load.cloned(),
        });
        self.place(&Row::from(guess));
        let id = row.id;
        self.go(async move {
            let Err(error) = change_entry(id, change).await else {
                return;
            };
            if error.is_missing() {
                self.forget(id); // another device removed it
            } else if let Some(undo) = undo {
                self.put_back(undo);
            }
            complain(&error);
        });
    }

    fn position(self, id: i64) -> Option<usize> {
        let rows = self.rows.peek();
        rows.as_ref()?.iter().position(|row| row.id == id)
    }

    fn put_back(mut self, undo: Undo) {
        if self.load.cloned() != undo.load {
            self.load_when_open();
            return;
        }
        let at = self.position(undo.before.id);
        let mut rows = self.rows.write();
        let rows = rows.get_or_insert_default();
        match at {
            Some(at) => rows[at] = undo.before,
            None => rows.insert(undo.at.min(rows.len()), undo.before),
        }
    }

    /// Adds a title to the favourites, or takes it out of them.
    pub(crate) fn toggle_favorite(self, row: &Row) {
        let change = EntryChange {
            is_favorite: Some(Some(!row.is_favorite)),
            ..EntryChange::default()
        };
        let id = row.id;
        self.go(async move {
            if let Err(error) = change_entry(id, change).await {
                complain(&error);
            }
        });
    }

    /// Marks a series' next episode; a press while the last one is on its way does nothing.
    pub(crate) fn watch_next(mut self, row: &Row) {
        if self.marking.peek().contains(&row.id) {
            return;
        }
        self.marking.write().push(row.id);
        let row = row.clone();
        self.go(async move {
            let (id, api) = (row.id, consume_context::<Api>());
            let marking = async move { mark_next(&api, &row).await };
            let answer = write_entry(id, marking, |marked| Some(marked)).await;
            self.marking.write().retain(|other| *other != id);
            match answer {
                Ok(entry) if is_caught_up(&entry) => {
                    let words = consume_context::<Words>();
                    let news = words.tr("That was the last episode known so far");
                    consume_context::<Toasts>().say(news);
                }
                Ok(_) => {}
                Err(error) => complain(&error),
            }
        });
    }

    /// Takes a title out of the library.
    pub(crate) fn remove(self, id: i64) {
        self.go(remove_from_library(id, complain));
    }
}

/// Changes the entry `id`, and tells every screen, this one too, what the server answered.
async fn change_entry(id: i64, change: EntryChange) -> Result<Entry, ApiError> {
    let api = consume_context::<Api>();
    let changing = async move { api.change_entry(id, &change).await };
    write_entry(id, changing, |saved| Some(saved)).await
}

fn complain(error: &ApiError) {
    if !is_over(error) {
        let words = consume_context::<Words>();
        consume_context::<Toasts>().complain(words.error(error));
    }
}
