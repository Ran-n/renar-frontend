/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.740794
+ Revised: 	2026/12/25 02:50:27.740794
*/

//! A field the server can change too. Writing its text back on every key loses letters when typing is fast, so the field
//! keeps its own, and a new field takes its place when another text comes.

use dioxus::prelude::*;

/// What a field starts with.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Start {
    /// Counts the fields, to tell a new one from the last.
    pub round: u32,
    /// Its first text.
    pub text: String,
}

/// The text of a field and the saved one it began as.
#[derive(Clone, Copy, PartialEq)]
pub struct Typed {
    text: Signal<String>,
    saved: CopyValue<String>,
    /// Whether something was typed since the text was last handed over to be saved.
    is_new: CopyValue<bool>,
    start: Signal<Start>,
}

/// A field that starts with `saved`.
pub fn use_typed(saved: &str) -> Typed {
    Typed {
        text: use_signal(|| saved.to_owned()),
        saved: use_hook(|| CopyValue::new(saved.to_owned())),
        is_new: use_hook(|| CopyValue::new(false)),
        start: use_signal(|| Start {
            round: 0,
            text: saved.to_owned(),
        }),
    }
}

impl Typed {
    /// The field to draw; the caller is redrawn when another takes its place.
    pub fn start(self) -> Start {
        self.start.read().clone()
    }

    /// The text now, without following changes.
    pub fn now(self) -> String {
        self.text.peek().clone()
    }

    /// The text now; the caller is redrawn with each key.
    pub fn text(self) -> String {
        self.text.read().clone()
    }

    /// Notes what the reader typed.
    pub fn edited(mut self, text: String) {
        self.text.set(text);
        self.is_new.set(true);
    }

    /// The text now, to be saved.
    pub fn hand_over(mut self) -> String {
        self.is_new.set(false);
        self.now()
    }

    /// The text couldn't be saved: it has to be handed over again.
    pub fn take_back(mut self) {
        self.is_new.set(true);
    }

    /// The text, when it hasn't been handed over since it was typed.
    pub fn left(self) -> Option<String> {
        self.is_new.peek().then(|| self.now())
    }

    /// Puts `text` in the field.
    pub fn write(mut self, text: &str) {
        if *self.text.peek() == text {
            return;
        }
        let round = self.start.peek().round + 1;
        self.text.set(text.to_owned());
        self.start.set(Start {
            round,
            text: text.to_owned(),
        });
    }

    /// The saved text is `saved` now. A field the reader typed in keeps theirs, to be saved next.
    pub fn follow(mut self, saved: &str) {
        let untouched = *self.text.peek() == *self.saved.read();
        self.saved.set(saved.to_owned());
        if untouched {
            self.write(saved);
        }
    }
}
