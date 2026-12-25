/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:08.450123
+ Revised: 	2026/12/25 02:17:08.450123
*/

//! The name typed before anybody is signed in, which signing in and signing up share.

use dioxus::core::provide_root_context;
use dioxus::prelude::*;

/// The name typed, for the whole run of the app.
#[derive(Clone, Copy, PartialEq)]
pub struct Draft {
    pub name: Signal<String>,
    /// Counts the times it was changed from another screen, so the field shows the new one.
    pub round: Signal<u32>,
}

impl Draft {
    /// Changes the name from another screen than the one that shows it.
    pub fn set_name(mut self, name: &str) {
        self.name.set(name.to_owned());
        *self.round.write() += 1;
    }
}

/// The draft, made the first time it is asked for.
pub fn draft() -> Draft {
    try_consume_context::<Draft>().unwrap_or_else(|| {
        provide_root_context(Draft {
            name: Signal::new_in_scope(String::new(), ScopeId::ROOT),
            round: Signal::new_in_scope(0, ScopeId::ROOT),
        })
    })
}
