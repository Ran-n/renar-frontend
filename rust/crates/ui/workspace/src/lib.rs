/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:14.611892
+ Revised: 	2026/12/25 01:41:28.848465
*/

//! The app's frame: it checks the saved session, draws the open screen, and keeps the tab bar.

mod back;
mod bars;
mod returns;

use dioxus::prelude::*;
use futures_util::StreamExt;
use renar_model_api::User;
use renar_model_i18n::Lang;
use renar_platform_api::{Api, Event};
use renar_platform_settings::Settings;
use renar_ui_auth::SignInScreen;
use renar_ui_library::{Library, LibraryScreen};
use renar_ui_shared::{
    Icon, MARK, Nav, Screen, Symbol, Theme, Trail, Words, painted, painted_as_the_system, use_words,
};
use renar_ui_title::TitleScreen;

use back::BackGesture;
use returns::Returns;

const TABS: [(Symbol, &str); 5] = [
    (Symbol::Library, "Library"),
    (Symbol::Explore, "Explore"),
    (Symbol::Upcoming, "Upcoming"),
    (Symbol::Stats, "Stats"),
    (Symbol::Person, "Profile"),
];

/// The language's key, the Flet app's.
const LANGUAGE: &str = "renar.lang";

/// The whole app. It finds the server ([`Api`]) and this device's [`Settings`] in the context.
#[component]
pub fn App() -> Element {
    let api = use_context::<Api>();
    let settings = use_context::<Settings>();
    let theme = use_signal(|| Theme::saved(&settings));
    use_context_provider(|| theme);
    let lang = use_signal(|| saved_language(&settings));
    use_context_provider(|| Words::new(lang));
    use_context_provider(Library::new);
    let first = if api.has_session() {
        Screen::Library
    } else {
        Screen::SignIn
    };
    let trail = use_signal(|| Trail::new(first));
    let nav = use_context_provider(|| Nav::new(trail));
    let own_colours = use_memo(move || painted(&theme.read()));
    let colours = if nav.is_signed_out() {
        painted_as_the_system()
    } else {
        own_colours()
    };
    use_effect(move || bars::paint(nav, &theme.read()));
    rsx! {
        style { {colours} }
        if !nav.is_signed_out() {
            Session {}
            Returns {}
        }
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

fn saved_language(settings: &Settings) -> Lang {
    let code: Option<String> = settings.get(LANGUAGE);
    code.and_then(|code| Lang::from_code(&code))
        .unwrap_or(Lang::English)
}

/// The signed-in reader's session, for as long as its screens are open: checked while the library already loads, then
/// kept up to date by the server's news. Signing out takes it away, and the open connection with it.
#[component]
fn Session() -> Element {
    use_future(|| async {
        let api = consume_context::<Api>();
        check_account(&api).await;
        let (news, mut heard) = futures_channel::mpsc::unbounded();
        let listening = api.listen(move |event| drop(news.unbounded_send(event)));
        let acting = async {
            while let Some(event) = heard.next().await {
                act_on(event, &api).await;
            }
        };
        futures_util::future::join(listening, acting).await;
        check_account(&api).await; // the server refused the session
    });
    rsx! {}
}

/// Brings this device up to date with one of the server's events.
async fn act_on(event: Event, api: &Api) {
    let own_echo = matches!(event, Event::Library | Event::Comments) && api.wrote_recently();
    if own_echo {
        return;
    }
    match event {
        Event::Settings | Event::Returned => check_account(api).await,
        Event::Library | Event::Notifications => consume_context::<Library>().refresh(),
        Event::Reconnected => {
            check_account(api).await;
            consume_context::<Library>().refresh();
        }
        Event::Comments | Event::Badge => {}
    }
}

/// Asks the server who is signed in: a refused session goes to sign-in, and an account's language and theme are taken
/// over. An unreachable server changes nothing.
async fn check_account(api: &Api) {
    match api.me().await {
        Ok(user) => apply_account(&user),
        Err(error) if error.is_signed_out() => {
            api.sign_out();
            consume_context::<Nav>().go(Screen::SignIn);
        }
        Err(error) => tracing::warn!(%error, "could not check the session"),
    }
}

fn apply_account(user: &User) {
    let settings = consume_context::<Settings>();
    let (words, mut theme) = (
        consume_context::<Words>(),
        consume_context::<Signal<Theme>>(),
    );
    match Lang::from_code(&user.language) {
        Some(lang) if lang != words.lang() => {
            settings.set(LANGUAGE, &lang.code());
            words.speak(lang);
            consume_context::<Library>().refresh(); // its titles are in the reader's language
        }
        _ => {}
    }
    let new = theme.peek().of_account(user);
    if let Some(new) = new {
        new.save(&settings);
        theme.set(new);
    }
}

#[component]
fn TabBar(open: &'static str) -> Element {
    let nav = use_context::<Nav>();
    let words = use_words();
    rsx! {
        nav { class: "nav",
            for (symbol , label) in TABS {
                button {
                    key: "{label}", class: if label == open { "on" }, aria_current: if label == open { "page" },
                    onclick: move |_| nav.go(if label == "Library" { Screen::Library } else { Screen::Missing(label) }),
                    span { class: "pill", Icon { symbol } }
                    {words.tr(label)}
                }
            }
        }
    }
}
