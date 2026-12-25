/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:32.628185
+ Revised: 	2026/12/25 02:50:32.628185
*/

//! One field of the account: what it holds, and what of it is saved.

use dioxus::prelude::*;
use renar_model_api::User;
use renar_ui_shared::Account;

/// Which field.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Which {
    /// The username.
    Name,
    /// The email address.
    Email,
}

/// One field.
#[derive(Clone, Copy, PartialEq)]
pub struct Row {
    /// Which.
    pub which: Which,
    /// What is typed.
    pub typed: Signal<String>,
    /// Counts the times its text was put there by the app.
    pub round: Signal<u32>,
    /// Whether it was to be saved empty.
    pub empty: Signal<bool>,
}

pub fn use_row(which: Which) -> Row {
    let account = use_context::<Account>();
    Row {
        which,
        typed: use_signal(|| {
            account
                .now()
                .map_or_else(String::new, |user| which.of(&user).to_owned())
        }),
        round: use_signal(|| 0),
        empty: use_signal(|| false),
    }
}

impl Which {
    /// What `user` has in it.
    pub fn of(self, user: &User) -> &str {
        match self {
            Self::Name => &user.username,
            Self::Email => &user.email,
        }
    }

    /// `typed` as it is sent: an address has no spaces, and some keyboards add one after every full stop.
    pub fn clean(self, typed: &str) -> String {
        match self {
            Self::Name => typed.trim().to_owned(),
            Self::Email => typed.split_whitespace().collect(),
        }
    }

    /// Whether saving `typed` would change nothing. The current address must never be sent as if it were new: alone, it
    /// cancels a change that waits.
    pub fn is_stored(self, typed: &str, user: &User) -> bool {
        match self {
            Self::Name => typed.trim() == user.username,
            Self::Email => same_address(typed, &user.email),
        }
    }
}

/// As the server compares them.
pub fn same_address(one: &str, other: &str) -> bool {
    one.trim().to_lowercase() == other.trim().to_lowercase()
}

impl Row {
    /// Puts `text` in it.
    pub fn show(mut self, text: &str) {
        if *self.typed.peek() != text {
            self.typed.set(text.to_owned());
            *self.round.write() += 1;
        }
    }

    /// Its text to save, once cleaned; `None` after saying that it can't be empty.
    pub fn filled(mut self) -> Option<String> {
        let clean = self.which.clean(&self.typed.peek());
        if self.which == Which::Email {
            self.show(&clean);
        }
        self.empty.set(clean.is_empty());
        (!clean.is_empty()).then_some(clean)
    }
}
