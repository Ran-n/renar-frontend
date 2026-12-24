/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:14.611892
+ Revised: 	2026/12/24 23:00:19.921791
*/

//! The app's frame: it checks the saved session, draws the open screen, and keeps the tab bar.

mod back;

use back::BackGesture;
use dioxus::prelude::*;
use renar_platform_api::{Api, ApiError};
use renar_ui_auth::SignInScreen;
use renar_ui_library::{Library, LibraryScreen};
use renar_ui_shared::{Icon, MARK, Nav, Screen, Symbol, Trail};
use renar_ui_title::TitleScreen;

const TABS: [(Symbol, &str); 5] = [
    (Symbol::Library, "Library"),
    (Symbol::Explore, "Explore"),
    (Symbol::Upcoming, "Upcoming"),
    (Symbol::Stats, "Stats"),
    (Symbol::Person, "Profile"),
];

/// The whole app.
#[component]
pub fn App() -> Element {
    let api = use_context_provider(Api::open);
    use_context_provider(Library::new);
    let first = if api.has_session() {
        Screen::Library
    } else {
        Screen::SignIn
    };
    let trail = use_signal(|| Trail::new(first));
    let nav = use_context_provider(|| Nav::new(trail));
    use_hook(|| check_session(api, nav));
    rsx! {
        for layer in nav.layers() {
            div { key: "{layer.key}", class: if layer.open { "layer" } else { "layer under" },
                OneScreen { screen: layer.screen }
            }
        }
        BackGesture {}
    }
}

#[component]
fn OneScreen(screen: Screen) -> Element {
    match screen {
        Screen::Starting => {
            rsx! { div { class: "screen", div { class: "loading", dangerous_inner_html: MARK } } }
        }
        Screen::SignIn => rsx! { SignInScreen {} },
        Screen::Title(entry) => rsx! { TitleScreen { entry: *entry } },
        Screen::Library => rsx! {
            div { class: "screen", LibraryScreen {} TabBar { open: "Library" } }
        },
        Screen::Missing(name) => rsx! {
            div { class: "screen",
                div { class: "message", strong { {name} } "Not ported yet" }
                TabBar { open: name }
            }
        },
    }
}

/// Asks the server about the saved session while the library already loads; a refused one goes to sign-in.
fn check_session(api: Api, nav: Nav) {
    if !api.has_session() {
        return;
    }
    spawn(async move {
        match api.me().await {
            Ok(user) => tracing::info!(id = user.id, "session restored"),
            Err(ApiError::SignedOut) => {
                api.sign_out();
                nav.go(Screen::SignIn);
            }
            Err(error) => tracing::warn!(%error, "could not check the saved session"),
        }
    });
}

#[component]
fn TabBar(open: &'static str) -> Element {
    let nav = use_context::<Nav>();
    rsx! {
        nav { class: "nav",
            for (symbol , label) in TABS {
                button {
                    key: "{label}", class: if label == open { "on" }, aria_current: if label == open { "page" },
                    onclick: move |_| nav.go(if label == "Library" { Screen::Library } else { Screen::Missing(label) }),
                    span { class: "pill", Icon { symbol } }
                    {label}
                }
            }
        }
    }
}
