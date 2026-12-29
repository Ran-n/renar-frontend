/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/29 09:25:35.992797
+ Revised: 	2026/12/29 09:25:35.992797
*/

//! The password, and the authenticator's code when the account has one, before the address changes: whoever holds an
//! unlocked phone must not be able to take the account.

use dioxus::prelude::*;
use renar_model_api::ProfileUpdate;
use renar_model_i18n::fill;
use renar_platform_api::ApiError;
use renar_ui_auth::wants_code;
use renar_ui_shared::{Account, Dialog, Field, Holds, Problem, Words, use_words};

use super::fields::Fields;

#[derive(Clone, Copy, PartialEq)]
struct Asking {
    fields: Fields,
    password: Signal<String>,
    code: Signal<String>,
    asks_code: Signal<bool>,
    problem: Signal<String>,
    words: Words,
}

impl Asking {
    fn send(mut self, change: &ProfileUpdate) {
        let (password, code) = (self.password.peek().clone(), self.code.peek());
        let code: String = code.split_whitespace().collect();
        if password.is_empty() {
            return self.complain("Enter your password");
        }
        if *self.asks_code.peek() && code.is_empty() {
            return self.complain("Enter the code");
        }
        self.problem.set(String::new());
        let change = ProfileUpdate {
            current_password: Some(password),
            code: Some(code).filter(|code| !code.is_empty()),
            ..change.clone()
        };
        self.fields
            .send_proven(change, move |error| self.refused(error));
    }

    fn refused(mut self, error: &ApiError) {
        // turned on elsewhere since the account was read
        if wants_code(error) {
            self.asks_code.set(true);
            self.complain("This account has an authenticator: enter its code too.");
        } else {
            self.problem.set(self.words.error(error));
        }
    }

    /// Not while the answer is awaited: it is told here.
    fn close(self) {
        let mut unproven = self.fields.unproven;
        if !*self.fields.busy.peek() {
            unproven.set(None);
        }
    }

    fn complain(mut self, line: &'static str) {
        self.problem.set(self.words.tr(line).to_owned());
    }
}

/// Asks for the proof that `change`, which has another address, needs, and says where the code will go.
#[component]
pub fn AskPassword(fields: Fields, change: ProfileUpdate) -> Element {
    let words = use_words();
    let account = use_context::<Account>();
    let asking = Asking {
        fields,
        password: use_signal(String::new),
        code: use_signal(String::new),
        asks_code: use_signal(|| account.now().is_some_and(|user| user.authenticator_enabled)),
        problem: use_signal(String::new),
        words,
    };
    let email = change.email.clone().unwrap_or_default();
    let line = words.tr("We'll send a code to {email}. Your email changes once you enter it.");
    let pressed = change.clone();
    rsx! {
        Dialog { title: words.tr("Change email"), onclose: move |()| asking.close(),
            actions: rsx! {
                button { class: "text", r#type: "button", disabled: (fields.busy)(), onclick: move |_| asking.close(), {words.tr("Cancel")} }
                button { class: "text", r#type: "button", disabled: (fields.busy)(), onclick: move |_| asking.send(&pressed),
                    {words.tr("Send code")}
                }
            },
            form { novalidate: true,
                onsubmit: move |event| {
                    event.prevent_default();
                    asking.send(&change);
                },
                p { {fill(line, &[("email", &email)])} }
                Field { label: "Current password", value: asking.password, holds: Holds::Password, first: true }
                if (asking.asks_code)() {
                    Field { label: "Authenticator code", value: asking.code, holds: Holds::Code }
                }
                Problem { text: (asking.problem)() }
                button { r#type: "submit", hidden: true }
            }
        }
    }
}
