/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:42.712543
+ Revised: 	2026/12/28 05:51:22.400779
*/

//! Keeping a screen up to date: it stays built under others, so it isn't made anew when the reader returns to it.

use dioxus::prelude::*;
use renar_ui_shared::{Screen, use_changes, use_is_open};

use crate::{List, Source};

/// Runs `load` each time `screen` becomes the open one, the first time too, and when something changes while it is open.
pub fn use_fresh(screen: Screen, load: impl Fn() + Copy + 'static) {
    let is_open = use_is_open(screen);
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

/// Keeps `list` of `screen` up to date as [`use_fresh`] does. When nothing changed while another screen was open, only its
/// first page is asked for: it says whether something came from elsewhere.
pub fn use_fresh_list<S: Source>(screen: Screen, list: List<S>) {
    let is_open = use_is_open(screen);
    let mut stale = use_hook(|| CopyValue::new(false));
    use_effect(move || {
        if !is_open() {
            return;
        }
        if stale.replace(false) {
            list.refresh();
        } else {
            list.check();
        }
    });
    use_changes(move |_| {
        if *is_open.peek() {
            list.refresh();
        } else {
            stale.set(true);
        }
    });
}
