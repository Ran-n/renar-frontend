/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:03:04.906765
+ Revised: 	2026/12/25 14:03:04.906765
*/

//! Rows asked for again.

use dioxus::prelude::*;

/// Puts `new` in `rows` when it says something else, so rows that came back the same aren't drawn again.
pub fn refill<T: PartialEq + 'static>(mut rows: Signal<Option<T>>, new: T) {
    if rows.peek().as_ref() != Some(&new) {
        rows.set(Some(new));
    }
}
