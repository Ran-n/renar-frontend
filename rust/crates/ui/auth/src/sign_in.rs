/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:09.173493
+ Revised: 	2026/12/28 12:03:41.570430
*/

//! Signing in with a username or address and the password.

use dioxus::prelude::*;
use renar_model_i18n::fill;
use renar_platform_api::{Api, ApiError, Credentials};
use renar_ui_shared::{
    Confirming, Field, Holds, IconButton, Nav, Password, Problem, Screen, Submit, Symbol, Why,
    Words, use_words,
};

use crate::account::go_in;
use crate::draft::draft;
use crate::frame::{Applied, Frame, Server, ServerField, use_server};
use crate::typed::sign_in_name;

/// The server's word for an account whose days without a confirmed address are over.
const NOT_CONFIRMED: &str = "email_not_confirmed";

#[derive(Clone, Copy, PartialEq)]
struct SignIn {
    username: Signal<String>,
    password: Signal<String>,
    /// Counts the times the password's field was emptied.
    round: Signal<u32>,
    busy: Signal<bool>,
    problem: Signal<String>,
    server: Server,
    words: Words,
}

impl SignIn {
    fn submit(mut self) {
        if *self.busy.peek() {
            return;
        }
        let (name, password) = (
            sign_in_name(&self.username.peek()),
            self.password.peek().clone(),
        );
        if name.is_empty() || password.is_empty() {
            self.problem
                .set(self.words.tr("Fill in both fields").to_owned());
            return;
        }
        self.problem.set(String::new());
        if self.server.apply() == Applied::Refused {
            return;
        }
        self.busy.set(true);
        spawn(async move {
            let done = self.send(&name, &password).await;
            self.busy.set(false);
            if let Err(error) = done {
                self.problem.set(self.refusal(&error));
            }
        });
    }

    async fn send(self, name: &str, password: &str) -> Result<(), ApiError> {
        let (api, nav) = (consume_context::<Api>(), consume_context::<Nav>());
        let who = Credentials {
            username: name,
            password,
        };
        let next = match api.sign_in(who).await {
            Ok(()) => return go_in(&api).await,
            Err(ApiError::Challenged(challenge)) => Screen::Authenticator(challenge),
            Err(ApiError::Refused { detail, .. }) if detail == NOT_CONFIRMED => {
                Screen::ConfirmEmail(Box::new(unconfirmed(name, password)))
            }
            Err(error) => return Err(error),
        };
        self.forget_password();
        nav.go(next);
        Ok(())
    }

    /// The screen stays built under the next one: it keeps the name, and not the password.
    fn forget_password(mut self) {
        self.password.set(String::new());
        *self.round.write() += 1;
    }

    fn refusal(self, error: &ApiError) -> String {
        let words = self.words;
        match error {
            ApiError::Refused { status: 429, .. } => words
                .tr("Too many attempts. Please wait a moment and try again")
                .to_owned(),
            ApiError::Refused { status: 403, .. } => words
                .tr("Access blocked. Contact support if this persists")
                .to_owned(),
            // whoever opened the server's field can see and mend the address
            ApiError::Unreachable if *self.server.shown.peek() => {
                let url = consume_context::<Api>().address();
                fill(
                    words.tr("Cannot reach {url}. Check the server address"),
                    &[("url", &url)],
                )
            }
            error => words.error(error),
        }
    }
}

/// An account that can't sign in until its address is confirmed. The address is only known when it is what was typed.
fn unconfirmed(name: &str, password: &str) -> Confirming {
    Confirming {
        why: Why::Refused,
        username: name.to_owned(),
        password: Some(Password(password.to_owned())),
        email: if name.contains('@') {
            name.to_owned()
        } else {
            String::new()
        },
        pending: None,
        days_left: None,
    }
}

/// The sign-in screen. A success opens the account's first screen.
#[component]
pub fn SignInScreen() -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let draft = use_hook(draft);
    let form = SignIn {
        username: draft.name,
        password: use_signal(String::new),
        round: use_signal(|| 0),
        busy: use_signal(|| false),
        problem: use_signal(String::new),
        server: use_server(),
        words,
    };
    let is_open = use_registration(form.server);
    let busy = (form.busy)();
    rsx! {
        Frame { server: form.server,
            p { {words.tr("Your films, shows & books in one place")} }
            form { novalidate: true,
                onsubmit: move |event| {
                    event.prevent_default();
                    form.submit();
                },
                // only a list's items are built anew when their key changes, which is what empties a field
                for round in [(draft.round)()] {
                    Field { key: "{round}", label: "Username or email", value: form.username, holds: Holds::Username,
                        disabled: busy, first: true,
                    }
                }
                for round in [(form.round)()] {
                    Field { key: "{round}", label: "Password", value: form.password, holds: Holds::Password, disabled: busy }
                }
                ServerField { server: form.server }
                Problem { text: (form.problem)() }
                Submit { symbol: Symbol::SignIn, label: words.tr("Log in"), busy }
            }
            // another server than the one that answered may take whoever comes
            if is_open() || form.server.is_edited() {
                IconButton { symbol: Symbol::SignUp, label: "No account? Register",
                    onclick: move |_| {
                        if form.server.apply() == Applied::Refused {
                            return;
                        }
                        form.forget_password();
                        nav.go(Screen::SignUp);
                    },
                }
            }
        }
    }
}

/// Whether anyone may sign up; yes while the server hasn't said, as the next screen says no by itself. Another `server`
/// is asked again.
fn use_registration(server: Server) -> ReadSignal<bool> {
    let mut open = use_signal(|| true);
    use_effect(move || {
        let asked = server.address();
        open.set(true);
        spawn(async move {
            let api = consume_context::<Api>();
            let answer = api.registration_status().await;
            if api.address() != asked {
                return; // it is the server before's
            }
            match answer {
                Ok(status) => open.set(status.registration_open),
                Err(error) => tracing::warn!(%error, "could not ask whether signing up is open"),
            }
        });
    });
    open.into()
}
