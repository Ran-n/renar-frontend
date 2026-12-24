/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:13.687769
+ Revised: 	2026/12/24 09:41:13.687769
*/

//! Which screen is open. Screens ask to go somewhere; the workspace draws it.

use dioxus::prelude::*;
use renar_model_library::Entry;

/// A place in the app.
#[derive(Debug, Clone, PartialEq)]
pub enum Screen {
    /// Waiting for the saved session's answer.
    Starting,
    /// Signing in.
    SignIn,
    /// The library.
    Library,
    /// A tab this test version doesn't have, by its name.
    Missing(&'static str),
    /// A title's page, opened from the library entry it is about.
    Title(Box<Entry>),
}

/// The open screen, shared through the context.
#[derive(Clone, Copy, PartialEq)]
pub struct Nav(Signal<Screen>);

impl Nav {
    /// Navigation over `screen`.
    #[must_use]
    pub const fn new(screen: Signal<Screen>) -> Self {
        Self(screen)
    }

    /// Opens `screen`.
    pub fn go(mut self, screen: Screen) {
        self.0.set(screen);
    }

    /// The open screen; the caller is redrawn when it changes.
    #[must_use]
    pub fn current(self) -> Screen {
        self.0.read().clone()
    }
}
