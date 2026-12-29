/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:07.993032
+ Revised: 	2026/12/29 09:25:36.480476
*/

//! Correcting an address that was never confirmed.

use dioxus::prelude::*;
use renar_platform_api::{Api, ApiError, Credentials, Owner};
use renar_ui_shared::{Dialog, Field, Holds, Problem, Toasts, Words, use_words};

use super::actions::Flow;
use super::left::Left;
use crate::account::{amend, ended};
use crate::typed::{self, address};

/// The server's word for an account whose authenticator must say yes too.
const CODE_NEEDED: &str = "code_required";

/// Whether `error` asks for the authenticator's code.
#[must_use]
pub fn wants_code(error: &ApiError) -> bool {
    matches!(error, ApiError::Refused { detail, .. } if detail == CODE_NEEDED)
}

#[derive(Clone, Copy, PartialEq)]
struct Edit {
    flow: Flow,
    email: Signal<String>,
    /// Asked of a session: a sign-in that was refused has it already.
    password: Signal<String>,
    code: Signal<String>,
    asks_code: Signal<bool>,
    busy: Signal<bool>,
    problem: Signal<String>,
    words: Words,
}

impl Edit {
    fn save(mut self) {
        let (email, code) = (address(&self.email.peek()), typed::code(&self.code.peek()));
        if *self.busy.peek() {
            return; // every save sends a code
        }
        if email.is_empty() {
            self.problem
                .set(self.words.tr("Enter an email address").to_owned());
            return;
        }
        if self.flow.by_session() && self.password.peek().is_empty() {
            let line = "Enter your password";
            self.problem.set(self.words.tr(line).to_owned());
            return;
        }
        if *self.asks_code.peek() && code.is_empty() {
            self.problem.set(self.words.tr("Enter the code").to_owned());
            return;
        }
        self.busy.set(true);
        let sending = self.send(email, Some(code).filter(|code| !code.is_empty()));
        // the dialog may close before the answer, which is the screen's
        self.flow.run(async move {
            let answer = self.flow.lasting(sending, Left::corrected).await;
            self.busy.set(false);
            match answer {
                Ok(email) => self.saved(&email),
                Err(error) => self.refused(&error),
            }
        });
    }

    fn send(
        self,
        email: String,
        code: Option<String>,
    ) -> impl Future<Output = Result<String, ApiError>> + use<> {
        let (api, login) = (consume_context::<Api>(), self.flow.login());
        let password = self.password.peek().clone();
        async move {
            let answer = match login {
                None => {
                    let owner = Owner {
                        password: &password,
                        code: code.as_deref(),
                    };
                    api.correct_email(&email, owner).await?
                }
                Some((username, password)) => {
                    let who = Credentials {
                        username: &username,
                        password: &password,
                    };
                    api.correct_email_of(who, &email, code.as_deref()).await?
                }
            };
            Ok(answer.email)
        }
    }

    fn saved(mut self, email: &str) {
        self.flow.target.write().corrected(email);
        if self.flow.by_session() {
            amend(|user| email.clone_into(&mut user.email));
        }
        self.flow.sent_again();
        consume_context::<Toasts>().say(self.words.tr("A new code has been sent"));
        self.flow.editing.set(false);
    }

    fn refused(mut self, error: &ApiError) {
        if self.flow.by_session() && ended(error) {
            return;
        }
        if wants_code(error) && !*self.asks_code.peek() {
            self.asks_code.set(true);
            let line = "This account has an authenticator: enter its code too.";
            self.complain(self.words.tr(line).to_owned());
        } else {
            self.complain(self.words.error(error));
        }
    }

    /// Says what is wrong where the reader is: in the dialog, or on the screen once it is closed.
    fn complain(mut self, problem: String) {
        if *self.flow.editing.peek() {
            self.problem.set(problem);
        } else {
            consume_context::<Toasts>().complain(problem);
        }
    }
}

/// Asks for the right address, and the authenticator's code once the server wants it.
#[component]
pub(super) fn EditEmail(flow: Flow) -> Element {
    let words = use_words();
    let edit = Edit {
        flow,
        email: use_signal(|| flow.target.peek().email.clone()),
        password: use_signal(String::new),
        code: use_signal(String::new),
        asks_code: flow.asks_code,
        busy: flow.correcting,
        problem: flow.not_corrected,
        words,
    };
    let mut editing = flow.editing;
    rsx! {
        Dialog {
            title: words.tr("Edit email address"), onclose: move |()| editing.set(false),
            actions: rsx! {
                button { class: "text", r#type: "button", onclick: move |_| editing.set(false), {words.tr("Cancel")} }
                button { class: "text", r#type: "button", disabled: (edit.busy)(), onclick: move |_| edit.save(),
                    {words.tr("Save")}
                }
            },
            form { novalidate: true,
                onsubmit: move |event| {
                    event.prevent_default();
                    edit.save();
                },
                Field { label: "Email", value: edit.email, holds: Holds::Email, first: true }
                if flow.by_session() {
                    Field { label: "Current password", value: edit.password, holds: Holds::Password }
                }
                if (edit.asks_code)() {
                    Field { label: "Authenticator code", value: edit.code, holds: Holds::Code }
                }
                Problem { text: (edit.problem)() }
                button { r#type: "submit", hidden: true }
            }
        }
    }
}
