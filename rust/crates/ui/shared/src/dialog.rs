/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:11.130133
+ Revised: 	2026/12/28 07:30:14.741412
*/

//! Questions on top of a screen. The back gesture closes the newest one before it leaves the screen, and the keyboard
//! stays in it while it is open (`dialog/focus.js`). One on a screen that another covers waits there: it owns nothing
//! until its screen is the open one again.

use dioxus::prelude::*;

use crate::Nav;
use crate::nav::Within;

/// Puts the focus in each dialog that opens, keeps Tab inside it, and gives the focus back when it closes. For the app's
/// frame, once.
pub fn use_dialog_focus() {
    use_effect(|| {
        document::eval(include_str!("dialog/focus.js"));
    });
}

/// An open dialog.
#[derive(Clone, Copy, PartialEq)]
struct Open {
    id: u32,
    /// The screen it is on; `None` over them all.
    within: Option<Within>,
    close: EventHandler,
}

/// The dialogs that are open, shared through the context.
#[derive(Clone, Copy, PartialEq)]
pub struct Dialogs {
    open: Signal<Vec<Open>>,
    next: Signal<u32>,
}

impl Dialogs {
    /// None open. Call it inside a component.
    #[must_use]
    pub fn new() -> Self {
        Self {
            open: Signal::new(Vec::new()),
            next: Signal::new(0),
        }
    }

    /// Whether one is seen; the caller is redrawn when it changes.
    #[must_use]
    pub fn any(self, nav: Nav) -> bool {
        self.newest(nav).is_some()
    }

    /// Closes the newest that is seen; `false` when none is.
    #[must_use]
    pub fn close_newest(self, nav: Nav) -> bool {
        let newest = self.newest(nav);
        newest.map(|close| close.call(())).is_some()
    }

    fn newest(self, nav: Nav) -> Option<EventHandler> {
        let open = self.open.read();
        let seen = open.iter().rfind(|dialog| nav.shows(dialog.within));
        seen.map(|dialog| dialog.close)
    }

    fn add(mut self, within: Option<Within>, close: EventHandler) -> u32 {
        let id = *self.next.peek();
        self.next.set(id + 1);
        self.open.write().push(Open { id, within, close });
        id
    }

    fn remove(mut self, id: u32) {
        self.open.write().retain(|dialog| dialog.id != id);
    }
}

impl Default for Dialogs {
    fn default() -> Self {
        Self::new()
    }
}

/// A dialog, open for as long as it is drawn. A press outside it, Escape and the back gesture ask `onclose` to stop
/// drawing it.
#[component]
pub fn Dialog(
    title: String,
    onclose: EventHandler,
    children: Element,
    actions: Element,
) -> Element {
    let dialogs = use_context::<Dialogs>();
    let id = use_hook(|| dialogs.add(try_consume_context(), onclose));
    use_drop(move || dialogs.remove(id));
    rsx! {
        div { class: "behind", onmousedown: move |_| onclose.call(()),
            div {
                class: "dialog", role: "dialog", aria_modal: "true", aria_label: "{title}", tabindex: "-1",
                onmousedown: move |event| event.stop_propagation(),
                h2 { dir: "auto", "{title}" }
                {children}
                div { class: "choices", {actions} }
            }
        }
    }
}

#[cfg(test)]
mod tests;
