/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:32.518373
+ Revised: 	2026/12/29 09:25:36.743094
*/

//! The name and the address, saved one at a time or together.

use dioxus::prelude::*;
use renar_model_api::{ProfileUpdate, User};
use renar_platform_api::ApiError;
use renar_ui_auth::{confirming, ended};
use renar_ui_shared::{
    Account, Field, Holds, IconButton, Nav, Screen, Symbol, Toasts, Why, Words, use_words,
};

use super::change::{change, waits};
use super::row::{Row, Which, use_row};
use crate::account::save;

/// What happens once it is saved: a field's own button stays, "Save changes" leaves.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Then {
    Stay,
    Leave,
}

/// Both fields.
#[derive(Clone, Copy, PartialEq)]
pub struct Fields {
    name: Row,
    email: Row,
    /// Something is being saved.
    pub busy: Signal<bool>,
    /// What is saved once the reader has given the password that another address needs.
    pub unproven: Signal<Option<ProfileUpdate>>,
    account: Account,
    words: Words,
}

pub fn use_fields() -> Fields {
    Fields {
        name: use_row(Which::Name),
        email: use_row(Which::Email),
        busy: use_signal(|| false),
        unproven: use_signal(|| None),
        account: use_context::<Account>(),
        words: use_words(),
    }
}

impl Fields {
    fn row(self, which: Which) -> Row {
        match which {
            Which::Name => self.name,
            Which::Email => self.email,
        }
    }

    /// Puts what the account has in the fields that still hold what it had `before`: nothing typed is lost.
    pub fn follow(self, before: Option<&User>) {
        let Some(user) = self.account.now() else {
            return;
        };
        for row in [self.name, self.email] {
            let untouched = before.is_none_or(|before| *row.typed.peek() == row.which.of(before));
            if untouched {
                row.show(row.which.of(&user));
            }
        }
    }

    /// Saves one field.
    fn save_one(self, which: Which) {
        let (Some(text), Some(user)) = (self.row(which).filled(), self.account.now()) else {
            return;
        };
        if which.is_stored(&text, &user) {
            self.row(which).show(which.of(&user));
            return;
        }
        self.send(change([(which, text)]), Then::Stay);
    }

    /// Saves what is different, and leaves.
    pub fn save_all(self) {
        let filled = [self.name, self.email].map(|row| row.filled().map(|text| (row.which, text)));
        let ([Some(name), Some(email)], Some(user)) = (filled, self.account.now()) else {
            return;
        };
        let different = [name, email];
        let different = different
            .into_iter()
            .filter(|(which, text)| !which.is_stored(text, &user));
        let change = change(different);
        if change == ProfileUpdate::default() {
            self.leave();
        } else {
            self.send(change, Then::Leave);
        }
    }

    /// Keeps the current address after all: sent alone, it cancels the change.
    pub fn cancel_change(self) {
        let Some(user) = self.account.now() else {
            return;
        };
        self.once(change([(Which::Email, user.email)]), move |_| {
            say(self.words.tr("Email change cancelled"));
        });
    }

    fn send(mut self, change: ProfileUpdate, then: Then) {
        if change.email.is_some() {
            return self.unproven.set(Some(change));
        }
        let sent = self.typed();
        self.once(change.clone(), move |user| {
            if then == Then::Leave {
                return self.leave();
            }
            self.show_saved(sent, &change, &user);
            say(self.words.tr("Saved"));
        });
    }

    /// Saves another address with the proof in `change`, and goes on to the code that was sent there. `refused` hears
    /// why it wasn't saved.
    pub fn send_proven(self, change: ProfileUpdate, refused: impl FnOnce(&ApiError) + 'static) {
        let sent = self.typed();
        let saved = move |user: User, change: &ProfileUpdate| {
            let mut unproven = self.unproven;
            unproven.set(None);
            self.show_saved(sent, change, &user);
            if waits(&user, change.email.as_ref()) {
                let who = Box::new(confirming(&user, Why::Reminded));
                consume_context::<Nav>().go(Screen::ConfirmEmail(who));
            } else {
                say(self.words.tr("Saved"));
            }
        };
        self.once_or(change.clone(), move |user| saved(user, &change), refused);
    }

    fn typed(self) -> [String; 2] {
        [self.name, self.email].map(|row| row.typed.peek().clone())
    }

    /// Shows what `user` has now in the fields that `change` wrote, when they still hold what was `sent`.
    fn show_saved(self, sent: [String; 2], change: &ProfileUpdate, user: &User) {
        for (row, sent) in [self.name, self.email].into_iter().zip(sent) {
            // a new address isn't the address yet; a field typed over meanwhile keeps its text
            if *row.typed.peek() == sent && row.which.changed_by(change) {
                row.show(row.which.of(user));
            }
        }
    }

    /// Saves `change` unless something is already being saved, then runs `done` if the screen is still there.
    fn once(self, change: ProfileUpdate, done: impl FnOnce(User) + 'static) {
        self.once_or(change, done, move |error| {
            consume_context::<Toasts>().complain(self.words.error(error));
        });
    }

    /// As [`Fields::once`]; `refused` hears why it wasn't saved.
    fn once_or(
        mut self,
        change: ProfileUpdate,
        done: impl FnOnce(User) + 'static,
        refused: impl FnOnce(&ApiError) + 'static,
    ) {
        if *self.busy.peek() {
            return;
        }
        self.busy.set(true);
        let saving = save(change);
        spawn(async move {
            let answer = saving.await;
            self.busy.set(false);
            match answer {
                Ok(user) => done(user),
                Err(error) if ended(&error) => {}
                Err(error) => refused(&error),
            }
        });
    }

    fn leave(self) {
        say(self.words.tr("Profile saved"));
        consume_context::<Nav>().go(Screen::Profile);
    }
}

fn say(line: &'static str) {
    consume_context::<Toasts>().say(line);
}

/// One field, with its own button to save it.
#[component]
pub fn FieldRow(fields: Fields, which: Which) -> Element {
    let words = use_words();
    let mut row = fields.row(which);
    let account = use_context::<Account>();
    let user = account.user().unwrap_or_default();
    let is_stored = which.is_stored(&row.typed.read(), &user);
    let can_save = !is_stored && !(fields.busy)();
    let (label, holds) = match which {
        Which::Name => ("Username", Holds::Username),
        Which::Email => ("Email", Holds::Email),
    };
    rsx! {
        div { class: "profile-field",
            // a key counts only in a list: a new one empties the field
            for round in [(row.round)()] {
                Field { key: "{round}", label, value: row.typed, holds, onedit: move |_: String| row.empty.set(false) }
            }
            IconButton { symbol: Symbol::Tick, label: "Save", disabled: !can_save, onclick: move |_| fields.save_one(which) }
        }
        if (row.empty)() {
            p { class: "profile-wrong", role: "alert", {words.tr("Required")} }
        }
    }
}
