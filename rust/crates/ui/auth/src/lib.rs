/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:13.218026
+ Revised: 	2026/12/25 01:41:26.909838
*/

//! Signing in with a username and password, and the check signing up needs.

mod human;

use dioxus::prelude::*;
pub use human::HumanField;
use renar_platform_api::{Api, Credentials};
use renar_ui_shared::{Icon, IconButton, MARK, Nav, Screen, Symbol, use_words};

/// The sign-in screen; a success opens the library.
#[component]
pub fn SignInScreen() -> Element {
    let api = use_context::<Api>();
    let nav = use_context::<Nav>();
    let words = use_words();
    let mut username = use_signal(String::new);
    let mut password = use_signal(String::new);
    let mut shown = use_signal(|| false);
    let mut busy = use_signal(|| false);
    let mut problem = use_signal(String::new);

    let submit = move |event: FormEvent| {
        event.prevent_default();
        if busy() {
            return;
        }
        if username.read().trim().is_empty() || password.read().is_empty() {
            problem.set(words.tr("Fill in both fields").to_owned());
            return;
        }
        busy.set(true);
        problem.set(String::new());
        let api = api.clone();
        spawn(async move {
            let (username, password) = (username.peek().clone(), password.peek().clone());
            let who = Credentials {
                username: username.trim(),
                password: &password,
            };
            let answer = api.sign_in(who).await;
            busy.set(false);
            match answer {
                Ok(()) => nav.go(Screen::Library),
                Err(error) => problem.set(words.error(&error)),
            }
        });
    };

    rsx! {
        main { class: "screen signed-out",
            form { class: "form", onsubmit: submit,
                div { dangerous_inner_html: MARK }
                h1 { "Renar" }
                p { {words.tr("Your films, shows & books in one place")} }
                // The fields keep their own text: writing it back from here loses letters when typing is fast.
                label { class: "field",
                    span { {words.tr("Username or email")} }
                    input {
                        name: "username", autocomplete: "username", autocapitalize: "none", disabled: busy(),
                        initial_value: "", oninput: move |event| username.set(event.value()),
                    }
                }
                label { class: "field",
                    span { {words.tr("Password")} }
                    input {
                        name: "password", autocomplete: "current-password", disabled: busy(),
                        r#type: if shown() { "text" } else { "password" },
                        initial_value: "", oninput: move |event| password.set(event.value()),
                    }
                    IconButton { symbol: Symbol::Eye, label: "Show password", onclick: move |_| shown.toggle() }
                }
                p { class: "problem", role: "alert", {problem} }
                button { class: "primary", r#type: "submit", aria_label: words.tr("Log in"), disabled: busy(),
                    Icon { symbol: Symbol::SignIn }
                }
            }
        }
    }
}
