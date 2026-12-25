/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:08.450123
+ Revised: 	2026/12/25 14:19:35.323341
*/

//! What is typed before anybody is signed in: the name, which signing in and signing up share, and the rest of the
//! sign-up. It lasts while the app runs and is never saved; passwords aren't here.

use dioxus::core::provide_root_context;
use dioxus::prelude::*;

/// What was typed, for the whole run of the app.
#[derive(Clone, Copy, PartialEq)]
pub struct Draft {
    pub name: Signal<String>,
    /// Counts the times it was changed from another screen, so the field shows the new one.
    pub round: Signal<u32>,
    /// The address typed on signing up.
    pub email: Signal<String>,
    /// The invite code typed there.
    pub invite: Signal<String>,
}

impl Draft {
    /// Changes the name from another screen than the one that shows it.
    pub fn set_name(mut self, name: &str) {
        self.name.set(name.to_owned());
        *self.round.write() += 1;
    }

    /// Forgets everything: it belongs to an account that was left, or names an address it no longer has.
    pub fn forget(mut self) {
        self.set_name("");
        self.email.set(String::new());
        self.invite.set(String::new());
    }
}

/// The draft, made the first time it is asked for.
pub fn draft() -> Draft {
    try_consume_context::<Draft>().unwrap_or_else(|| {
        provide_root_context(Draft {
            name: Signal::new_in_scope(String::new(), ScopeId::ROOT),
            round: Signal::new_in_scope(0, ScopeId::ROOT),
            email: Signal::new_in_scope(String::new(), ScopeId::ROOT),
            invite: Signal::new_in_scope(String::new(), ScopeId::ROOT),
        })
    })
}
