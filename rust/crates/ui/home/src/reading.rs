/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:29.663777
+ Revised: 	2026/12/29 21:51:38.395395
*/

//! The saves of one book card: the quick taps, the typed page, and "Mark as read".

mod typed;

use std::rc::Rc;
use std::time::Duration;

use dioxus::prelude::*;
use renar_model_api::{Entry, EntryChange};
use renar_platform_api::{Api, ApiError};
use renar_ui_shared::{
    Toasts, Words, outlive, spawn_in, unsent, use_unsent, use_words, write_entry,
};
use tokio::sync::Mutex;

use crate::next_episode::finished;
use crate::pages::Pages;
use crate::session::is_over;
use crate::wording::books::typed_page;

/// How long the taps must rest before their total is sent.
const REST: Duration = Duration::from_millis(600);

/// One book's card. Its state outlives a reload of the list.
#[derive(Clone, Copy, PartialEq)]
pub struct Reading {
    entry: i64,
    pages: Signal<Pages>,
    /// What the page's field holds.
    typed: Signal<String>,
    /// Counts the times the field was given another text: it is then built again.
    round: Signal<u32>,
    problem: Signal<String>,
    /// The typed page is on its way.
    sending: Signal<bool>,
    /// The page the server is being told now.
    under_way: CopyValue<Option<i32>>,
    finishing: Signal<bool>,
    /// Held during a save, so the server gets them in order.
    turn: Signal<Rc<Mutex<()>>>,
    words: Words,
}

/// The state of `entry`'s card, following each reload of it.
pub fn use_reading(entry: &Entry) -> Reading {
    let words = use_words();
    let (saved, total) = (entry.pages_read, entry.pages_total);
    let reading = Reading {
        entry: entry.id,
        pages: use_signal(|| Pages::new(saved, total)),
        typed: use_signal(|| saved.to_string()),
        round: use_signal(|| 0),
        problem: use_signal(String::new),
        sending: use_signal(|| false),
        under_way: use_hook(|| CopyValue::new(None)),
        finishing: use_signal(|| false),
        turn: use_signal(Rc::default),
        words,
    };
    use_effect(use_reactive(&(saved, total), move |(saved, total)| {
        reading.reload(saved, total);
    }));
    use_unsent(move |()| reading.send_now());
    use_drop(move || reading.leave());
    reading
}

fn change(pages: i32) -> EntryChange {
    EntryChange {
        pages_read: Some(Some(pages)),
        ..EntryChange::default()
    }
}

/// Saves `change` of `entry`, to the end when its card goes, and tells every screen, Home too.
fn save(entry: i64, change: EntryChange) -> impl Future<Output = Result<Entry, ApiError>> + use<> {
    let api = consume_context::<Api>();
    let saving = async move { api.change_entry(entry, &change).await };
    write_entry(entry, saving, |saved| Some(saved))
}

impl Reading {
    /// Where the book is; the caller is redrawn when it moves.
    pub fn pages(self) -> Pages {
        *self.pages.read()
    }

    /// Why the typed page wasn't saved; empty when nothing is wrong.
    pub fn problem(self) -> String {
        self.problem.read().clone()
    }

    /// Which build of the field is on screen; the caller is redrawn when it changes.
    pub fn round(self) -> u32 {
        *self.round.read()
    }

    /// The field's text as it is built.
    pub fn text(self) -> String {
        self.typed.peek().clone()
    }

    /// Whether "Mark as read" waits for the server.
    pub fn is_finishing(self) -> bool {
        *self.finishing.read()
    }

    /// The reader types.
    pub fn typing(mut self, text: String) {
        self.typed.set(text);
    }

    fn reload(mut self, saved: i32, total: Option<i32>) {
        let before = *self.pages.peek();
        let mut now = before;
        now.reload(saved, total);
        if now == before {
            return;
        }
        self.pages.set(now);
        if now.shown() != before.shown() {
            self.repaint();
        }
    }

    /// Puts the page on screen in the field too.
    fn repaint(mut self) {
        let text = self.pages.peek().shown().to_string();
        self.problem.set(String::new());
        if *self.typed.peek() != text {
            self.typed.set(text);
            self.round += 1;
        }
    }

    fn run(self, work: impl Future<Output = ()> + 'static) {
        spawn_in(self.pages.origin_scope(), work);
    }

    async fn save(mut self, pages: i32) -> Result<Entry, ApiError> {
        self.under_way.set(Some(pages));
        let answer = save(self.entry, change(pages)).await;
        self.under_way.set(None);
        answer
    }

    /// The app or the session is about to end: what the taps and the field still keep back goes out now.
    fn send_now(self) {
        // nothing is held for nothing: a browser asks before the tab goes while anything is
        if self.kept_back().is_none() {
            return;
        }
        let (held, tap) = (unsent().hold(), self.pages.peek().newest_tap());
        self.run(async move {
            let _held = held;
            self.send_taps(tap).await;
        });
        self.submit();
    }

    /// The card goes, from the rows or with the whole screen: what it kept back is sent without it.
    fn leave(self) {
        let Some(pages) = self.kept_back() else {
            return;
        };
        if *self.under_way.peek() == Some(pages) || !consume_context::<Api>().has_session() {
            return;
        }
        let saving = save(self.entry, change(pages));
        drop(outlive(async move {
            if let Err(error) = saving.await
                && !is_over(&error)
            {
                let words = consume_context::<Words>();
                consume_context::<Toasts>().complain(words.error(&error));
            }
        }));
    }

    /// The page in the field, when it is another one than the card shows.
    fn typed_anew(self) -> Option<i32> {
        typed_page(&self.typed.peek()).filter(|typed| *typed != self.pages.peek().shown())
    }

    /// The page typed or tapped that the server hasn't been told.
    fn kept_back(self) -> Option<i32> {
        let pages = *self.pages.peek();
        self.typed_anew()
            .or_else(|| pages.to_send(pages.newest_tap()))
    }

    /// Moves on by `step` at once, from the page in the field also when that isn't saved yet; one save carries the total
    /// once the taps rest.
    pub fn tap(mut self, step: i32) {
        let mut pages = *self.pages.peek();
        if let Some(typed) = self.typed_anew() {
            pages.go_to(typed);
        }
        let tap = pages.tap(step);
        self.pages.set(pages);
        self.repaint();
        self.run(async move {
            renar_platform_time::sleep(REST).await;
            self.send_taps(tap).await;
        });
    }

    async fn send_taps(mut self, tap: u64) {
        let turn = self.turn.peek().clone();
        let _held = turn.lock().await;
        let Some(pages) = self.pages.peek().to_send(tap) else {
            return;
        };
        match self.save(pages).await {
            Ok(entry) => {
                if self.pages.write().took(tap, entry.pages_read) {
                    self.repaint();
                }
            }
            Err(error) if is_over(&error) => {}
            Err(error) => {
                consume_context::<Toasts>().complain(self.words.error(&error));
                if self.pages.write().failed(tap) {
                    self.repaint();
                }
            }
        }
    }

    /// Marks the book as read, once however often it is pressed.
    pub fn finish(mut self) {
        if *self.finishing.peek() {
            return;
        }
        self.finishing.set(true);
        self.run(async move {
            let answer = save(self.entry, finished()).await;
            self.finishing.set(false);
            match answer {
                Ok(_) => {}
                Err(error) if is_over(&error) => {}
                Err(error) => consume_context::<Toasts>().complain(self.words.error(&error)),
            }
        });
    }
}

#[cfg(test)]
mod tests;
