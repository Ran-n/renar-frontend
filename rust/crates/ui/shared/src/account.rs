/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:10.837570
+ Revised: 	2026/12/25 02:17:10.837570
*/

//! Who is signed in, as the server last said. `renar-ui-auth` keeps it up to date; screens only read it.

use dioxus::prelude::*;
use renar_model_api::User;

/// The signed-in reader, shared through the context.
#[derive(Clone, Copy, PartialEq)]
pub struct Account {
    user: Signal<Option<User>>,
    /// The reader closed the reminder to confirm the address.
    dismissed: Signal<bool>,
    /// Counts what was saved from here.
    saves: CopyValue<u64>,
}

impl Account {
    /// Nobody yet. Call it inside a component.
    #[must_use]
    pub fn new() -> Self {
        Self {
            user: Signal::new(None),
            dismissed: Signal::new(false),
            saves: CopyValue::new(0),
        }
    }

    /// The reader; the caller is redrawn when anything about them changes.
    #[must_use]
    pub fn user(self) -> Option<User> {
        self.user.read().clone()
    }

    /// The reader now, without following changes.
    #[must_use]
    pub fn now(self) -> Option<User> {
        self.user.peek().clone()
    }

    /// Whether the address waits to be confirmed and the reader hasn't put the reminder away.
    #[must_use]
    pub fn needs_reminding(self) -> bool {
        let unconfirmed = self
            .user
            .read()
            .as_ref()
            .is_some_and(|user| !user.email_confirmed);
        unconfirmed && !*self.dismissed.read()
    }

    /// How often something of the account was saved: an answer asked for before a save is older than it.
    #[must_use]
    pub fn saves(self) -> u64 {
        *self.saves.peek()
    }

    /// Something of the account was just saved.
    pub fn note_save(mut self) {
        *self.saves.write() += 1;
    }

    /// Puts the reminder away until the app is opened again, or another address waits.
    pub fn dismiss_reminder(mut self) {
        self.dismissed.set(true);
    }

    /// Takes the server's word for who is signed in; `None` when nobody is.
    pub fn set(mut self, user: Option<User>) {
        if *self.user.peek() == user {
            return;
        }
        let id = user.as_ref().map(|user| user.id);
        let was_waiting = self
            .user
            .peek()
            .as_ref()
            .is_some_and(|before| Some(before.id) == id && !before.email_confirmed);
        if !was_waiting {
            self.dismissed.set(false);
        }
        self.user.set(user);
    }
}

impl Default for Account {
    fn default() -> Self {
        Self::new()
    }
}
