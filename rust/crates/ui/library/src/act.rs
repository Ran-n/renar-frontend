/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:30.606249
+ Revised: 	2026/12/25 02:50:30.606249
*/

//! What the reader does to a title from the shelf, and what other screens did to one.

use dioxus::prelude::*;
use renar_model_api::{Entry, EntryChange, Status};
use renar_platform_api::{Api, ApiError};
use renar_ui_lists::is_over;
use renar_ui_shared::{Change, Changes, Toasts, Words};

use crate::Library;
use crate::next::{is_caught_up, mark_next_episode};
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
            Change::Everything => self.refresh(),
        }
    }

    fn take(mut self, row: &Row) {
        for (filter, rows) in self.seen.write().iter_mut() {
            put(rows, row, filter);
        }
        // an answer still on its way may have been written before the change
        if self.place(row) == Put::Unplaced || self.loading.cloned() {
            self.load();
        }
    }

    /// Shows `row` as it is now.
    fn place(mut self, row: &Row) -> Put {
        let Some(mut rows) = self.rows.peek().clone() else {
            return Put::Same;
        };
        let done = put(&mut rows, row, &self.filter.peek());
        if done == Put::Changed {
            self.rows.set(Some(rows));
        }
        done
    }

    fn forget(mut self, id: i64) {
        for (_, rows) in self.seen.write().iter_mut() {
            rows.retain(|row| row.id != id);
        }
        if self.position(id).is_some()
            && let Some(rows) = self.rows.write().as_mut()
        {
            rows.retain(|row| row.id != id);
        }
        if self.loading.cloned() {
            self.load();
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
            let answer = consume_context::<Api>().change_entry(id, &change).await;
            if let (Err(_), Some(undo)) = (&answer, undo) {
                self.put_back(undo);
            }
            tell(answer);
        });
    }

    fn position(self, id: i64) -> Option<usize> {
        let rows = self.rows.peek();
        rows.as_ref()?.iter().position(|row| row.id == id)
    }

    fn put_back(mut self, undo: Undo) {
        if self.load.cloned() != undo.load {
            self.load();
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
            tell(consume_context::<Api>().change_entry(id, &change).await);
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
            let answer = mark_next_episode(&consume_context::<Api>(), &row).await;
            self.marking.write().retain(|id| *id != row.id);
            if answer.as_ref().is_ok_and(is_caught_up) {
                let words = consume_context::<Words>();
                let news = words.tr("That was the last episode known so far");
                consume_context::<Toasts>().say(news);
            }
            tell(answer);
        });
    }

    /// Takes a title out of the library.
    pub(crate) fn remove(self, id: i64) {
        self.go(async move {
            match consume_context::<Api>().remove_entry(id).await {
                Ok(()) => consume_context::<Changes>().note(Change::Removed(id)),
                Err(error) => complain(&error),
            }
        });
    }
}

/// Tells every screen, this one too, what the server answered; or the reader, why it refused.
fn tell(answer: Result<Entry, ApiError>) {
    match answer {
        Ok(entry) => consume_context::<Changes>().note(Change::Entry(Box::new(entry))),
        Err(error) => complain(&error),
    }
}

fn complain(error: &ApiError) {
    if !is_over(error) {
        let words = consume_context::<Words>();
        consume_context::<Toasts>().complain(words.error(error));
    }
}
