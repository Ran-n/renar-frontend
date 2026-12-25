/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.683793
+ Revised: 	2026/12/25 02:50:28.683793
*/

//! A search that starts on another screen, such as the Library when it finds nothing.

use dioxus::prelude::*;
use renar_model_api::Kind;

/// A search another screen hands to Explore, shared through the context: hand it over, then open Explore.
#[derive(Clone, Copy, PartialEq)]
pub struct Handed(pub(crate) Signal<Option<(Option<Kind>, String)>>);

impl Handed {
    /// Nothing handed over. Call it inside a component.
    #[must_use]
    pub fn new() -> Self {
        Self(Signal::new(None))
    }

    /// Explore will look for `text` among titles of `kind`, or of every kind.
    pub fn search(mut self, text: impl Into<String>, kind: Option<Kind>) {
        self.0.set(Some((kind, text.into())));
    }
}

impl Default for Handed {
    fn default() -> Self {
        Self::new()
    }
}
