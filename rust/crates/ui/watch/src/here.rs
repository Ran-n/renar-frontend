/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.903813
+ Revised: 	2026/12/25 02:50:47.903813
*/

//! Whether the screen a piece of work started from is still the open one. A screen stays built under the next, so its
//! late answers must not ask or say anything over it.

use dioxus::prelude::*;
use renar_ui_shared::Nav;

/// The screen that provided it, shared with everything drawn in it.
#[derive(Clone, Copy, PartialEq)]
pub struct Here {
    nav: Nav,
    /// How many screens were built when this one opened, itself included; 0 until that is known.
    depth: Signal<usize>,
}

impl Here {
    /// Whether the screen is the open one. For handlers and tasks: a component that draws by it isn't redrawn.
    #[must_use]
    pub fn is_open(self) -> bool {
        let depth = *self.depth.peek();
        depth == 0 || self.nav.layers().len() == depth
    }
}

/// Marks the screen that calls it, for itself and for everything drawn in it.
#[must_use]
pub fn use_here() -> Here {
    let nav = use_context::<Nav>();
    let depth = use_signal(|| 0);
    // counted in a task, which follows no signal: the screen isn't redrawn each time another opens
    use_future(move || {
        let mut depth = depth;
        async move { depth.set(nav.layers().len()) }
    });
    use_context_provider(|| Here { nav, depth })
}
