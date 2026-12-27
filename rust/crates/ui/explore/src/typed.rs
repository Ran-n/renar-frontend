/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:29.103543
+ Revised: 	2026/12/25 02:50:29.103543
*/

//! A text field whose text the app can change too. Writing it back on every key loses letters when typing is fast, so the
//! field keeps its own text and a new one takes its place when the app puts another in.

use std::rc::Rc;

use dioxus::core::{ScopeId, current_scope_id};
use dioxus::prelude::*;
use renar_ui_shared::spawn_in;

/// What a field starts with.
#[derive(Debug, Clone, PartialEq, Default)]
struct Start {
    /// Counts the fields, to tell a new one from the last.
    round: u32,
    text: String,
}

/// The text of a field.
#[derive(Clone, Copy, PartialEq)]
pub struct Typed {
    text: Signal<String>,
    start: Signal<Start>,
    input: Signal<Option<Rc<MountedData>>>,
    /// The cursor goes to the field as soon as there is one.
    wants_cursor: Signal<bool>,
    scope: ScopeId,
}

impl Typed {
    /// An empty one. Call it inside a component.
    pub fn new() -> Self {
        Self {
            text: Signal::new(String::new()),
            start: Signal::new(Start::default()),
            input: Signal::new(None),
            wants_cursor: Signal::new(false),
            scope: current_scope_id(),
        }
    }

    /// The text now, without the spaces around it and without following changes.
    pub fn now(self) -> String {
        self.text.peek().trim().to_owned()
    }

    /// Whether nothing is typed; the caller is redrawn when the text changes.
    pub fn is_empty(self) -> bool {
        self.text.read().is_empty()
    }

    /// Puts `text` in the field.
    pub fn write(mut self, text: &str) {
        let round = self.start.peek().round + 1;
        self.input.set(None);
        self.text.set(text.to_owned());
        self.start.set(Start {
            round,
            text: text.to_owned(),
        });
    }

    /// Puts the cursor in the field, now or when it is drawn.
    pub fn focus(mut self) {
        let input = self.input.peek().clone();
        if let Some(input) = input {
            spawn_in(self.scope, async move {
                // a field that can't take the cursor still works
                drop(input.set_focus(true).await);
            });
        } else {
            self.wants_cursor.set(true);
        }
    }

    fn drawn(mut self, input: Rc<MountedData>) {
        self.input.set(Some(input));
        if *self.wants_cursor.peek() {
            self.wants_cursor.set(false);
            self.focus();
        }
    }

    /// A field that is hidden and shown again starts with what was typed.
    fn gone(mut self) {
        let text = self.text.peek().clone();
        self.input.set(None);
        self.start.write().text = text;
    }
}

/// The field for `typed`, named `name` for everyone. `onedit` runs after each key.
#[component]
pub fn TypedField(
    typed: Typed,
    name: &'static str,
    #[props(default = "text")] keyboard: &'static str,
    onedit: Option<EventHandler>,
) -> Element {
    let mut text = typed.text;
    let start = typed.start.read().clone();
    use_drop(move || typed.gone());
    rsx! {
        for start in [start] {
            input {
                key: "{start.round}", r#type: "text", inputmode: keyboard, enterkeyhint: "search",
                autocomplete: "off", placeholder: name, aria_label: name, initial_value: start.text.clone(),
                oninput: move |event| {
                    text.set(event.value());
                    if let Some(onedit) = onedit {
                        onedit.call(());
                    }
                },
                onmounted: move |event| typed.drawn(event.data()),
            }
        }
    }
}
