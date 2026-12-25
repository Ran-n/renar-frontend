/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:42.712543
+ Revised: 	2026/12/25 02:50:42.712543
*/

//! Keeping a screen up to date: it stays built under others, so it isn't made anew when the reader returns to it.

use dioxus::prelude::*;
use renar_ui_shared::{Nav, Screen, use_changes};

/// Runs `load` each time `screen` becomes the open one, the first time too, and when something changes while it is open.
pub fn use_fresh(screen: Screen, load: impl Fn() + Copy + 'static) {
    let nav = use_context::<Nav>();
    let is_open = use_memo(move || {
        let layers = nav.layers();
        layers
            .iter()
            .any(|layer| layer.open && layer.screen == screen)
    });
    use_effect(move || {
        if is_open() {
            load();
        }
    });
    use_changes(move |_| {
        if *is_open.peek() {
            load();
        }
    });
}
