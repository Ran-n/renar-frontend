/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:33.055938
+ Revised: 	2026/12/25 02:50:33.055938
*/

//! Knowing when a screen is opened again: it stays built under others, so it isn't made anew.

use dioxus::prelude::*;
use renar_ui_shared::{Nav, Screen};

/// Runs `opened` each time `screen` becomes the open one, the first time too.
pub fn use_opened(screen: Screen, mut opened: impl FnMut() + 'static) {
    let nav = use_context::<Nav>();
    let is_open = use_memo(move || {
        let layers = nav.layers();
        layers
            .iter()
            .any(|layer| layer.open && layer.screen == screen)
    });
    use_effect(move || {
        if is_open() {
            opened();
        }
    });
}
