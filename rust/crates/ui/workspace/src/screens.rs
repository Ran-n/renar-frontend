/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:11.757412
+ Revised: 	2026/12/25 02:17:11.757412
*/

//! Which component draws each screen.

use dioxus::prelude::*;
use renar_ui_auth::{
    AuthenticatorScreen, ConfirmEmailScreen, ConfirmReminder, SignInScreen, SignUpScreen,
    WelcomeScreen,
};
use renar_ui_library::LibraryScreen;
use renar_ui_security::SecurityScreen;
use renar_ui_shared::{Loading, Nav, Screen, TabBar};
use renar_ui_title::TitleScreen;

/// The screen `screen`; a tab has the bar under it and the reminder to confirm the address above it.
#[component]
pub fn OneScreen(screen: Screen) -> Element {
    match screen {
        Screen::Starting => rsx! { div { class: "screen", Loading {} } },
        Screen::SignIn => rsx! { SignInScreen {} },
        Screen::SignUp => rsx! { SignUpScreen {} },
        Screen::ConfirmEmail(who) => rsx! { ConfirmEmailScreen { who: *who } },
        Screen::Authenticator(challenge) => rsx! { AuthenticatorScreen { challenge } },
        Screen::Welcome => rsx! { WelcomeScreen {} },
        Screen::Security => rsx! { SecurityScreen {} },
        Screen::Library => rsx! { Tab { open: "Library", LibraryScreen {} } },
        Screen::Title(opening) => rsx! { TitleScreen { opening: *opening } },
        other => rsx! {
            Tab { open: other.tab().unwrap_or_default(), div { class: "message", "not ported yet" } }
        },
    }
}

#[component]
fn Tab(open: &'static str, children: Element) -> Element {
    let nav = use_context::<Nav>();
    rsx! {
        div { class: "screen",
            {children}
            ConfirmReminder {}
            TabBar { open, onpick: move |name| nav.go(Screen::of_tab(name)) }
        }
    }
}
