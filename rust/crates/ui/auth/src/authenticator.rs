/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:07.682342
+ Revised: 	2026/12/28 05:51:17.092062
*/

//! The authenticator's part of signing in, after a right password: its code, or setting one up for an account that must
//! have one.

use dioxus::prelude::*;
use renar_platform_api::{Api, ApiError, Challenge};
use renar_ui_shared::{
    Account, Field, Holds, IconButton, MARK, Nav, Problem, Symbol, Words, use_unsent, use_words,
};

use crate::account::{ended, go_in};
use crate::saved::type_again;
use crate::set_up::SetUp;
use crate::typed;

#[derive(Clone, Copy, PartialEq)]
struct Entry {
    challenge: CopyValue<Challenge>,
    typed: Signal<String>,
    /// The server took the code, which is spent: what is left is to go in.
    accepted: Signal<bool>,
    busy: Signal<bool>,
    problem: Signal<String>,
    words: Words,
}

fn use_entry(challenge: Challenge) -> Entry {
    let words = use_words();
    use_hook(|| Entry {
        // the set-up takes its own code
        accepted: Signal::new(challenge.must_set_up),
        challenge: CopyValue::new(challenge),
        typed: Signal::new(String::new()),
        busy: Signal::new(false),
        problem: Signal::new(String::new()),
        words,
    })
}

impl Entry {
    /// Sends the code, once, and goes in; after a code was accepted, only goes in.
    fn submit(mut self) {
        if *self.busy.peek() {
            return;
        }
        let code = typed::code(&self.typed.peek());
        if code.is_empty() && !*self.accepted.peek() {
            self.problem.set(self.words.tr("Enter the code").to_owned());
            return;
        }
        self.busy.set(true);
        self.problem.set(String::new());
        spawn(async move {
            let done = self.send(&code).await;
            self.busy.set(false);
            if let Err(error) = done {
                self.refused(&error);
            }
        });
    }

    async fn send(mut self, code: &str) -> Result<(), ApiError> {
        let api = consume_context::<Api>();
        let accepted = *self.accepted.peek();
        if !accepted {
            let challenge = self.challenge.peek().clone();
            api.sign_in_with_code(&challenge, code).await?;
            self.accepted.set(true);
        }
        go_in(&api).await
    }

    fn refused(mut self, error: &ApiError) {
        let accepted = *self.accepted.peek();
        // before that, a 401 is a wrong code or a sign-in that took too long
        if accepted && ended(error) {
            return;
        }
        self.problem.set(self.words.error(error));
        if !accepted {
            type_again();
        }
    }
}

/// Leaving half way leaves nobody signed in, though the server may have started the session already: the next start
/// would open an account whose recovery codes were never saved. The same when the app closes while they are shown.
fn use_no_half_session(entry: Entry) {
    let (api, account) = (use_context::<Api>(), use_context::<Account>());
    let leave = move || {
        if api.has_session() && account.now().is_none() {
            api.sign_out();
        }
    };
    let closing = leave.clone();
    use_unsent(move |()| {
        let shows_codes = entry.challenge.peek().must_set_up && !*entry.busy.peek();
        if shows_codes {
            closing();
        }
    });
    use_drop(leave);
}

/// Asks for the authenticator's code, or sets one up when `challenge` says that the account must have it.
#[component]
pub fn AuthenticatorScreen(challenge: Challenge) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let must_set_up = challenge.must_set_up;
    let entry = use_entry(challenge.clone());
    use_no_half_session(entry);
    rsx! {
        main { class: "screen signed-out auth-long", div { class: "form",
            div { class: "auth-mark", dangerous_inner_html: MARK }
            if must_set_up {
                h1 { class: "auth-title", {words.tr("Set up an authenticator")} }
                p { {words.tr("Your account needs an authenticator before it can sign in.")} }
                SetUp { challenge, busy: (entry.busy)(), onsaved: move |()| entry.submit() }
                Problem { text: (entry.problem)() }
            } else {
                h1 { class: "auth-title", {words.tr("Authenticator code")} }
                p { {words.tr("Enter the 6-digit code from your authenticator app, or one of your recovery codes.")} }
                EnterCode { entry }
            }
            IconButton { symbol: Symbol::Back, label: "Back to login", onclick: move |_| nav.back() }
        } }
    }
}

#[component]
fn EnterCode(entry: Entry) -> Element {
    let words = use_words();
    let busy = (entry.busy)();
    rsx! {
        form { class: "auth-steps", novalidate: true,
            onsubmit: move |event| {
                event.prevent_default();
                entry.submit();
            },
            div { class: "auth-again",
                Field { label: "Code", value: entry.typed, holds: Holds::Code, first: true }
            }
            Problem { text: (entry.problem)() }
            button { class: "auth-filled wide", r#type: "submit", disabled: busy, aria_busy: busy, {words.tr("Sign in")} }
        }
    }
}
