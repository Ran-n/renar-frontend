/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:07.993032
+ Revised: 	2026/12/25 02:17:07.993032
*/

//! Correcting an address that was never confirmed.

use dioxus::prelude::*;
use renar_model_api::User;
use renar_platform_api::{Api, ApiError, Credentials};
use renar_ui_shared::{Account, Dialog, Field, Holds, Problem, Toasts, Words, use_words};

use super::actions::Flow;
use crate::account::ended;
use crate::typed::{self, address};

/// The server's word for an account whose authenticator must say yes too.
const CODE_NEEDED: &str = "code_required";

#[derive(Clone, Copy, PartialEq)]
struct Edit {
    flow: Flow,
    email: Signal<String>,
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
        if *self.asks_code.peek() && code.is_empty() {
            self.problem.set(self.words.tr("Enter the code").to_owned());
            return;
        }
        self.busy.set(true);
        spawn(async move {
            let answer = self
                .send(&email, Some(code.as_str()).filter(|code| !code.is_empty()))
                .await;
            self.busy.set(false);
            match answer {
                Ok(email) => self.saved(&email),
                Err(error) => self.refused(&error),
            }
        });
    }

    async fn send(self, email: &str, code: Option<&str>) -> Result<String, ApiError> {
        let api = consume_context::<Api>();
        let answer = match self.flow.login() {
            None => api.correct_email(email).await?,
            Some((username, password)) => {
                let who = Credentials {
                    username: &username,
                    password: &password,
                };
                api.correct_email_of(who, email, code).await?
            }
        };
        Ok(answer.email)
    }

    fn saved(mut self, email: &str) {
        self.flow.target.write().corrected(email);
        let account = consume_context::<Account>();
        if let Some(user) = account.now().filter(|_| self.flow.by_session()) {
            account.set(Some(User {
                email: email.to_owned(),
                ..user
            }));
        }
        self.flow.sent_again();
        consume_context::<Toasts>().say(self.words.tr("A new code has been sent"));
        self.flow.editing.set(false);
    }

    fn refused(mut self, error: &ApiError) {
        if self.flow.by_session() && ended(error) {
            return;
        }
        let needs_code =
            matches!(error, ApiError::Refused { status: 401, detail } if detail == CODE_NEEDED);
        if needs_code && !*self.asks_code.peek() {
            self.asks_code.set(true);
            let line = "This account has an authenticator: enter its code too.";
            self.problem.set(self.words.tr(line).to_owned());
        } else {
            self.problem.set(self.words.error(error));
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
        code: use_signal(String::new),
        asks_code: flow.asks_code,
        busy: use_signal(|| false),
        problem: use_signal(String::new),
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
                if (edit.asks_code)() {
                    Field { label: "Authenticator code", value: edit.code, holds: Holds::Code }
                }
                Problem { text: (edit.problem)() }
                button { r#type: "submit", hidden: true }
            }
        }
    }
}
