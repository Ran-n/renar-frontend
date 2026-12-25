/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:43.908498
+ Revised: 	2026/12/25 10:20:10.317133
*/

//! One discussion on screen: what is loaded of it, and what the reader does to it.

use dioxus::prelude::*;
use renar_model_api::Comment;
use renar_platform_api::{Api, ApiError, Mark, Order, Thread};

use super::order;
use super::rows::{change, rate_mine};
use super::writing::{Writing, use_writing};
use crate::home::{Home, use_home};
use crate::reactions::Tally;
use crate::report::Reported;

/// A dialog over the discussion, about one of its comments.
#[derive(Debug, Clone, PartialEq)]
pub enum Asking {
    /// What to do with somebody else's.
    More {
        comment: i64,
        author: i64,
        name: String,
    },
    /// Whether to block its author.
    Block { author: i64, name: String },
    /// Whether to delete the reader's own.
    Delete(i64),
}

/// The discussion, for its parts to draw and act on.
#[derive(Clone, Copy, PartialEq)]
pub struct Talk {
    thread: CopyValue<Thread>,
    /// What is loaded; `None` until the first page is.
    pub rows: Signal<Option<Vec<Comment>>>,
    /// Why the first page isn't there.
    pub problem: Signal<Option<ApiError>>,
    /// The order asked for.
    pub order: Signal<Order>,
    /// Whether there are later pages.
    pub more: Signal<bool>,
    /// The dialogs that are open.
    pub asking: Signal<Vec<Asking>>,
    /// What the reader is writing.
    pub writing: Writing,
    pub(super) home: Home,
    /// The order `rows` came in.
    pub(super) shown_order: CopyValue<Order>,
    /// How many comments the pages so far had, where the next one starts.
    pub(super) counted: CopyValue<usize>,
    /// Counts the loads: an older answer is dropped.
    pub(super) load: CopyValue<u32>,
    /// A comment went since the last page that was shown, so every later one moved.
    pub(super) removed: CopyValue<bool>,
    pub(super) paging: Signal<bool>,
}

/// The discussion `thread`, already loading.
pub fn use_talk(thread: &Thread) -> Talk {
    let start = use_hook(order::saved);
    let talk = Talk {
        thread: use_hook(|| CopyValue::new(thread.clone())),
        rows: use_signal(|| None),
        problem: use_signal(|| None),
        order: use_signal(|| start),
        more: use_signal(|| false),
        asking: use_signal(Vec::new),
        writing: use_writing(thread),
        home: use_home(),
        shown_order: use_hook(|| CopyValue::new(start)),
        counted: use_hook(|| CopyValue::new(0)),
        load: use_hook(|| CopyValue::new(0)),
        removed: use_hook(|| CopyValue::new(false)),
        paging: use_signal(|| false),
    };
    use_hook(|| talk.reload());
    talk
}

impl Talk {
    /// Under what it is.
    pub fn thread(self) -> Thread {
        self.thread.cloned()
    }

    /// Turns the order round, remembers it and loads the discussion in it.
    pub fn turn(mut self) {
        let order = order::other(self.order.cloned());
        self.order.set(order);
        order::save(order);
        self.reload();
    }

    /// Posts what is in the box.
    pub fn send(self) {
        let sent = self.writing.text();
        self.post(sent, None);
    }

    /// Posts the reply being written to `comment`.
    pub fn send_reply(self, comment: i64) {
        let sent = self.writing.reply(comment).unwrap_or_default();
        self.post(sent, Some(comment));
    }

    fn post(self, sent: String, to: Option<i64>) {
        let text = sent.trim().to_owned();
        if text.is_empty() {
            return;
        }
        let (thread, posting) = (self.thread(), self.writing.posting());
        let work = move |api: Api| async move {
            let posted = api.post_comment(&thread, &text, to).await;
            if posted.is_ok() {
                posting.done(&sent, to);
            }
            posted
        };
        self.home.once(work, move |_| self.reload());
    }

    /// Deletes the reader's comment `id`, with the replies under it.
    pub fn delete(self, id: i64) {
        self.home.once(
            move |api| async move { api.delete_comment(id).await },
            move |()| self.reload_without(),
        );
    }

    /// Loads again after comments went: the later pages moved too.
    pub fn reload_without(mut self) {
        self.removed.set(true);
        self.reload();
    }

    /// The server has the reader's `mark` on the comment `id`.
    pub fn mark(self, id: i64, mark: Mark) {
        self.edit(id, |row| Tally::from(&*row).after(mark).put_on_comment(row));
    }

    /// The server knows whether the reader reported the comment `id`.
    pub fn report(self, id: i64, reported: Reported) {
        self.edit(id, |row| row.reported_by_me = reported.into());
    }

    fn edit(mut self, id: i64, mut edit: impl FnMut(&mut Comment)) {
        if let Some(rows) = self.rows.write().as_mut() {
            change(rows, id, &mut edit);
        }
    }

    /// The reader rates what this discussion is about as `rating` now.
    pub fn rate(mut self, rating: Option<i32>) {
        if let Some(rows) = self.rows.write().as_mut() {
            rate_mine(rows, rating);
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
