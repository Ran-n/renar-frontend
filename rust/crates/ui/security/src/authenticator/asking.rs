/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:10.354904
+ Revised: 	2026/12/25 02:17:10.354904
*/

//! Asking for a current code before the server acts.

use dioxus::prelude::*;
use renar_ui_auth::{ended, type_again};
use renar_ui_shared::{Field, Holds, Problem, use_words};

use super::{Security, grant};

/// What a current code is asked for.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(super) enum Wish {
    NewCodes,
    TurnOff,
}

#[derive(Clone, Copy, PartialEq)]
struct Asking {
    security: Security,
    wish: Wish,
    typed: Signal<String>,
    busy: Signal<bool>,
    problem: Signal<String>,
}

impl Asking {
    /// Sends the code, once: a second time it would be refused as already used.
    fn send(mut self) {
        if *self.busy.peek() {
            return;
        }
        let words = self.security.words;
        let code: String = self.typed.peek().split_whitespace().collect();
        if code.is_empty() {
            self.problem.set(words.tr("Enter the code").to_owned());
            return;
        }
        self.busy.set(true);
        self.problem.set(String::new());
        let sent = grant(self.wish, code);
        spawn(async move {
            match sent.await {
                None => {}
                Some(Ok(())) => self.security.reload(),
                Some(Err(error)) if ended(&error) => {}
                Some(Err(error)) => {
                    self.busy.set(false);
                    self.problem.set(words.error(&error));
                    type_again();
                }
            }
        });
    }
}

/// Asks for a current code; Cancel returns to the status.
#[component]
pub(super) fn AskCode(security: Security, wish: Wish) -> Element {
    let words = use_words();
    let asking = Asking {
        security,
        wish,
        typed: use_signal(String::new),
        busy: use_signal(|| false),
        problem: use_signal(String::new),
    };
    let busy = (asking.busy)();
    rsx! {
        form { class: "security-ask", novalidate: true,
            onsubmit: move |event| {
                event.prevent_default();
                asking.send();
            },
            p { {words.tr("Enter a current code from your authenticator app")} }
            div { class: "auth-again",
                Field { label: "Code", value: asking.typed, holds: Holds::Code }
            }
            Problem { text: (asking.problem)() }
            div { class: "security-choices",
                button { class: "text", r#type: "button", disabled: busy, onclick: move |_| security.reload(),
                    {words.tr("Cancel")}
                }
                button { class: "security-filled", r#type: "submit", disabled: busy, aria_busy: busy,
                    {words.tr("Confirm")}
                }
            }
        }
    }
}
