/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:07.682342
+ Revised: 	2026/12/29 21:51:38.312497
*/

//! The authenticator's part of signing in, after a right password: its code, or setting one up for an account that must
//! have one.

use dioxus::prelude::*;
use renar_platform_api::{Api, ApiError, Challenge};
use renar_ui_shared::{
    Account, Field, Holds, IconButton, MARK, Nav, Problem, Symbol, Toasts, Words, use_at_the_end,
    use_words,
};

use crate::account::go_in;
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
        if accepted && *error == ApiError::SessionOver {
            return self.start_again(error);
        }
        self.problem.set(self.words.error(error));
        if !accepted {
            type_again();
        }
    }

    /// The server refused the session that the right code opened. The code is spent, so nothing here can be pressed again:
    /// the way in starts at the password.
    fn start_again(self, error: &ApiError) {
        consume_context::<Toasts>().complain(self.words.error(error));
        consume_context::<Nav>().back();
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
    use_at_the_end(move |()| {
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

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_platform_api::{Api, ApiError, Challenge, Credentials};
    use renar_platform_settings::Settings;
    use renar_ui_shared::testing::{live, serve, use_app_on};
    use renar_ui_shared::{Nav, Screen, Toasts};

    use super::{Entry, use_entry};

    #[component]
    fn Asked(server: String, challenge: Challenge) -> Element {
        use_app_on(&server);
        use_context_provider(Settings::default);
        let entry = use_entry(challenge);
        use_context_provider(|| entry);
        rsx! {}
    }

    /// A server that takes the code, and not the session it gives for it.
    fn forgetful() -> String {
        serve(|asked| match asked {
            "POST /auth/login" => (
                401,
                r#"{"detail": "code_required", "challenge": "proof"}"#.into(),
            ),
            "POST /auth/login/code" => (
                200,
                r#"{"access_token": "new", "token_type": "bearer"}"#.into(),
            ),
            _ => (
                401,
                r#"{"detail": "Could not validate credentials"}"#.into(),
            ),
        })
    }

    async fn challenge(server: &str) -> Challenge {
        let who = Credentials {
            username: "ana",
            password: "right",
        };
        match Api::at(server, None).sign_in(who).await {
            Err(ApiError::Challenged(challenge)) => challenge,
            other => panic!("no challenge: {other:?}"),
        }
    }

    /// The button did nothing from then on, without a word.
    #[tokio::test]
    async fn a_session_refused_after_the_right_code_is_told_and_starts_again_at_the_password() {
        let server = forgetful();
        let challenge = challenge(&server).await;
        let screen = Screen::Authenticator(challenge.clone());
        let mut dom = VirtualDom::new_with_props(Asked, AskedProps { server, challenge });
        dom.rebuild_in_place();
        dom.in_scope(ScopeId::APP, || {
            let nav = consume_context::<Nav>();
            nav.go(Screen::SignIn);
            nav.go(screen.clone());
            let mut entry = consume_context::<Entry>();
            entry.typed.set("123456".to_owned());
            entry.submit();
        });
        let said =
            |dom: &VirtualDom| dom.in_scope(ScopeId::APP, || consume_context::<Toasts>().now());
        live(&mut dom, |dom| said(dom).is_some()).await;
        assert!(said(&dom).is_some_and(|said| said.starts_with("Your session has ended")));
        dom.in_scope(ScopeId::APP, || {
            assert!(consume_context::<Nav>().is_open(&Screen::SignIn));
        });
    }
}
