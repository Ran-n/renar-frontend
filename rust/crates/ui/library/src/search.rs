/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:31.133876
+ Revised: 	2026/12/29 20:30:02.637789
*/

//! Searching the library while the reader types.

use std::time::Duration;

use dioxus::prelude::*;
use renar_platform_api::LibraryFilter;

use crate::Library;

/// How long after the last letter the search goes out.
const PAUSE: Duration = Duration::from_millis(400);

impl Library {
    /// The search box holds `text` now: it is searched for once the reader stops typing.
    pub(crate) fn typing(mut self, text: String) {
        self.typed.set(text);
        let turn = self.next_turn();
        self.go(async move {
            renar_platform_time::sleep(PAUSE).await;
            if self.turn.cloned() == turn && self.is_new() {
                self.search();
            }
        });
    }

    /// Searches now; for the same text, asks again.
    pub(crate) fn search(self) {
        self.next_turn();
        let wanted = self.typed.peek().trim().to_owned();
        self.change(|filter| filter.search = wanted);
    }

    /// Empties the search box and shows everything the filters let through.
    pub(crate) fn clear_search(self) {
        self.empty_the_box();
        self.change(|filter| filter.search = String::new());
    }

    /// Shows the whole library.
    pub(crate) fn clear_filters(self) {
        self.empty_the_box();
        self.change(|filter| *filter = LibraryFilter::default());
    }

    pub(crate) fn empty_the_box(mut self) {
        self.next_turn();
        self.typed.set(String::new());
        *self.round.write() += 1;
    }

    /// Whether what is typed isn't what is on screen: spaces around it don't count.
    fn is_new(self) -> bool {
        self.typed.peek().trim() != self.filter.peek().search
    }

    fn next_turn(mut self) -> u32 {
        let turn = self.turn.cloned().wrapping_add(1);
        self.turn.set(turn);
        turn
    }
}
