/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:10.589591
+ Revised: 	2026/12/25 02:17:10.589591
*/

//! Changing the password. Every other session of the account ends; this one goes on.

use dioxus::prelude::*;
use renar_model_api::PasswordChange;
use renar_platform_api::{Api, ApiError};
use renar_ui_auth::ended;
use renar_ui_shared::{
    Account, Dialog, Field, Holds, IconButton, Problem, Symbol, Toasts, Words, use_words,
};

use crate::deletion::Act;

/// The server refuses a mistyped password with a 401, like an ended session: only its words tell them apart.
const MISTYPED: &str = "Current password is incorrect";

fn is_mistyped(error: &ApiError) -> bool {
    matches!(error, ApiError::Refused { status: 401, detail } if detail == MISTYPED)
}

#[derive(Clone, Copy, PartialEq)]
struct Change {
    current: Signal<String>,
    new: Signal<String>,
    code: Signal<String>,
    busy: Signal<bool>,
    problem: Signal<String>,
    words: Words,
}

impl Change {
    fn filled(self) -> PasswordChange {
        let code: String = self.code.peek().split_whitespace().collect();
        PasswordChange {
            current_password: self.current.peek().clone(),
            new_password: self.new.peek().clone(),
            code: Some(code).filter(|code| !code.is_empty()),
        }
    }

    fn save(mut self, onclose: EventHandler) {
        if *self.busy.peek() {
            return;
        }
        self.busy.set(true);
        self.problem.set(String::new());
        let change = self.filled();
        spawn(async move {
            let done = consume_context::<Api>().change_password(&change).await;
            self.busy.set(false);
            match done {
                Ok(()) => {
                    consume_context::<Toasts>().say(self.words.tr("Password changed"));
                    onclose.call(());
                }
                Err(error) if !is_mistyped(&error) && ended(&error) => {}
                Err(error) => self.problem.set(self.words.error(&error)),
            }
        });
    }
}

/// Asks for the current password and the new one, and for the authenticator's code when the account has one.
#[component]
pub fn ChangePassword(onclose: EventHandler) -> Element {
    let words = use_words();
    let account = use_context::<Account>();
    let has_authenticator = account
        .user()
        .is_some_and(|user| user.authenticator_enabled);
    let change = Change {
        current: use_signal(String::new),
        new: use_signal(String::new),
        code: use_signal(String::new),
        busy: use_signal(|| false),
        problem: use_signal(String::new),
        words,
    };
    rsx! {
        Dialog { title: words.tr("Change password"), onclose,
            actions: rsx! {
                IconButton { symbol: Symbol::Clear, label: "Cancel", onclick: move |_| onclose.call(()) }
                Act { symbol: Symbol::Tick, name: words.tr("Save"), busy: (change.busy)(),
                    onact: move |()| change.save(onclose),
                }
            },
            form { novalidate: true,
                onsubmit: move |event| {
                    event.prevent_default();
                    change.save(onclose);
                },
                Field { label: "Current password", value: change.current, holds: Holds::Password }
                Field { label: "New password (min 8 chars)", value: change.new, holds: Holds::NewPassword }
                if has_authenticator {
                    Field { label: "Authenticator code", value: change.code, holds: Holds::Code }
                }
                Problem { text: (change.problem)() }
                button { r#type: "submit", hidden: true }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_platform_api::ApiError;

    use super::is_mistyped;

    #[test]
    fn a_mistyped_password_is_not_an_ended_session() {
        let refused = |detail: &str| ApiError::Refused {
            status: 401,
            detail: detail.into(),
        };
        assert!(is_mistyped(&refused("Current password is incorrect")));
        assert!(!is_mistyped(&refused("Could not validate credentials")));
        assert!(!is_mistyped(&ApiError::Unreachable));
    }
}
