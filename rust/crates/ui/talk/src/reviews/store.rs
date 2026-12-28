/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.754639
+ Revised: 	2026/12/28 12:03:42.588742
*/

//! The reviews on screen, and what the reader does to them.

use dioxus::prelude::*;
use renar_model_api::Review;
use renar_platform_api::{Api, ApiError, Mark, Post, TitleRef};
use renar_ui_shared::{Change, Words, refill, use_changes};
use renar_ui_watch::complain;

use crate::failure::is_over;
use crate::home::{Home, Job, use_home};
use crate::reactions::{Press, Tally, react};
use crate::report::Reported;

/// A dialog over the reviews.
#[derive(Debug, Clone, PartialEq)]
pub enum Asking {
    /// Writing the reader's review: a new one, or this one again.
    Write(Option<Box<Review>>),
    /// What to do with somebody else's.
    More {
        review: i64,
        author: i64,
        name: String,
    },
    /// Whether to block its author.
    Block { author: i64, name: String },
    /// Whether to delete the reader's own.
    Delete(i64),
}

/// The reviews of one title, for their parts to draw and act on.
#[derive(Clone, Copy, PartialEq)]
pub struct Shelf {
    title: CopyValue<TitleRef>,
    /// What is loaded; `None` until it is.
    pub rows: Signal<Option<Vec<Review>>>,
    /// The load failed with nothing to show.
    pub failed: Signal<bool>,
    /// The dialogs that are open.
    pub asking: Signal<Vec<Asking>>,
    /// Where what is sent goes on until it is answered.
    pub home: Home,
    /// Counts the loads: an older answer is dropped.
    load: CopyValue<u32>,
    /// Counts what the reader did to the rows: an answer on its way meanwhile may be from before it.
    edits: CopyValue<u32>,
}

/// The reviews of `title`, already loading.
pub fn use_shelf(title: &TitleRef) -> Shelf {
    let shelf = Shelf {
        title: use_hook(|| CopyValue::new(title.clone())),
        rows: use_signal(|| None),
        failed: use_signal(|| false),
        asking: use_signal(Vec::new),
        home: use_home(),
        load: use_hook(|| CopyValue::new(0)),
        edits: use_hook(|| CopyValue::new(0)),
    };
    use_hook(|| shelf.reload());
    // another device wrote, or somebody was blocked on their profile
    use_changes(move |change| {
        if change == Change::Everything {
            shelf.reload();
        }
    });
    shelf
}

impl Shelf {
    /// What they are about.
    pub fn title(self) -> TitleRef {
        self.title.cloned()
    }

    /// Loads them again. What is on screen stays until they are there.
    pub fn reload(mut self) {
        let (load, edits) = (self.load.cloned() + 1, self.edits.cloned());
        self.load.set(load);
        self.home.run(async move {
            let (api, title) = (consume_context::<Api>(), self.title());
            let answer = api.reviews(&title).await;
            if self.load.cloned() != load {
                return;
            }
            match answer {
                Ok(_) if self.edits.cloned() != edits => self.reload(), // it may be from before the edit
                Ok(rows) => {
                    self.failed.set(false);
                    refill(self.rows, rows);
                }
                Err(error) if is_over(&error) => {}
                Err(error) => {
                    tracing::warn!(%error, "the reviews couldn't be loaded");
                    self.not_loaded(&error);
                }
            }
        });
    }

    fn not_loaded(mut self, error: &ApiError) {
        let has_some = self
            .rows
            .peek()
            .as_ref()
            .is_some_and(|rows| !rows.is_empty());
        if has_some {
            let words = consume_context::<Words>();
            complain(error, Some(words.tr("Could not load reviews")));
        } else {
            self.failed.set(true);
        }
    }

    /// The reader asked again for what failed.
    pub fn retry(mut self) {
        self.failed.set(false);
        self.rows.set(None);
        self.reload();
    }

    /// Whether the reader has a review here. No while nothing is loaded.
    pub fn has_mine(self) -> bool {
        self.rows.read().iter().flatten().any(|row| row.mine)
    }

    /// Deletes the reader's review `id`.
    pub fn delete(self, id: i64) {
        self.home.once(
            Job::Delete(id),
            move |api| async move { api.delete_review(id).await },
            move |()| self.reload(),
        );
    }

    /// The reader pressed a pill of the review `id`.
    pub fn react(self, id: i64, press: Press) {
        let post = Post::Review(id);
        react(self.home, (post, press), move |mine| self.mark(id, mine));
    }

    /// The server has `mine` as the reader's reaction to the review `id`.
    pub fn mark(self, id: i64, mine: Option<Mark>) {
        self.edit(id, |row| Tally::from(&*row).with(mine).put_on_review(row));
    }

    /// The server knows whether the reader reported the review `id`.
    pub fn report(self, id: i64, reported: Reported) {
        self.edit(id, |row| row.reported_by_me = reported.into());
    }

    fn edit(mut self, id: i64, edit: impl FnOnce(&mut Review)) {
        let mut rows = self.rows.write();
        if let Some(row) = rows.iter_mut().flatten().find(|row| row.id == id) {
            edit(row);
            *self.edits.write() += 1;
        }
    }

    /// Opens a dialog. One that is there already is still at work, out of sight, and stays the only one.
    pub fn ask(mut self, asking: Asking) {
        if !self.asking.peek().contains(&asking) {
            self.asking.write().push(asking);
        }
    }

    /// The dialog is done.
    pub fn answered(mut self, asking: &Asking) {
        self.asking.write().retain(|open| open != asking);
    }
}

#[cfg(test)]
mod tests;
