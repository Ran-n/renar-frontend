/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:10.974035
+ Revised: 	2026/12/25 02:17:10.974035
*/

//! What changed on this device, told to every screen that is still built under the open one: a status set on a title's
//! page reaches the Library's row without loading it again.

use dioxus::prelude::*;
use renar_model_api::Entry;

/// How many are remembered: far more than one frame can bring.
const KEPT: usize = 64;

/// One change.
#[derive(Debug, Clone, PartialEq)]
pub enum Change {
    /// An entry of the reader's library is new or different.
    Entry(Box<Entry>),
    /// The entry with this id left the library.
    Removed(i64),
    /// Anything may be different (another device, a long absence): load again what is shown.
    Everything,
}

/// The changes, shared through the context.
#[derive(Clone, Copy, PartialEq)]
pub struct Changes(Signal<Vec<(u64, Change)>>);

impl Changes {
    /// None yet. Call it inside a component.
    #[must_use]
    pub fn new() -> Self {
        Self(Signal::new(Vec::new()))
    }

    /// Tells every screen.
    pub fn note(mut self, change: Change) {
        let number = self.last() + 1;
        let mut changes = self.0.write();
        if changes.len() == KEPT {
            changes.remove(0);
        }
        changes.push((number, change));
    }

    fn last(self) -> u64 {
        self.0.peek().last().map_or(0, |(number, _)| *number)
    }
}

impl Default for Changes {
    fn default() -> Self {
        Self::new()
    }
}

/// Hands each change from now on to `heard`, once.
pub fn use_changes(mut heard: impl FnMut(Change) + 'static) {
    let changes = use_context::<Changes>();
    let mut seen = use_hook(|| CopyValue::new(changes.last()));
    use_effect(move || {
        let new: Vec<_> = changes
            .0
            .read()
            .iter()
            .filter(|(number, _)| *number > seen())
            .cloned()
            .collect();
        for (number, change) in new {
            seen.set(number);
            heard(change);
        }
    });
}
