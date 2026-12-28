/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.418292
+ Revised: 	2026/12/28 05:51:23.590287
*/

//! The themes the reader built: putting one on, sharing it, deleting it, and taking in one of somebody else's.

mod delete;
mod fingerprint;
mod import;
mod item;
mod share;

use dioxus::prelude::*;
use renar_model_api::User;
use renar_model_i18n::fill;
use renar_model_theme::Custom;
use renar_platform_api::ApiError;
use renar_platform_settings::Settings;
use renar_ui_auth::ended;
use renar_ui_profile::{Retry, refresh, use_opened};
use renar_ui_shared::{
    Account, Icon, IconButton, Loading, Nav, Problem, Screen, Symbol, use_words,
};

use crate::locked::Locked;
use crate::page::Page;
use crate::store::{name_of, switch_back, themes, use_active};
use import::Import;
use item::Item;

const USING: &str = r#"Using "{label}""#;

/// The list, read again each time the screen is opened: the builder may have changed it.
#[component]
pub fn CustomThemesScreen() -> Element {
    let words = use_words();
    let settings = use_context::<Settings>();
    let mut built = use_signal(|| themes(&settings));
    let read = move || built.set(themes(&consume_context::<Settings>()));
    use_opened(Screen::CustomThemes, read);
    let mut importing = use_signal(|| false);
    let actions = rsx! {
        IconButton { symbol: Symbol::Inbox, label: "Import a theme", onclick: move |_| importing.set(true) }
    };
    rsx! {
        Page { title: words.tr("Custom themes"), actions,
            Themes { built, onchange: move |()| built.set(themes(&consume_context::<Settings>())) }
        }
        if importing() {
            Import { onclose: move |()| importing.set(false),
                onchange: move |()| built.set(themes(&consume_context::<Settings>())),
            }
        }
    }
}

#[component]
fn Themes(built: Signal<Option<Vec<Custom>>>, onchange: EventHandler) -> Element {
    let words = use_words();
    let account = use_context::<Account>();
    let mut problem = use_signal(|| None::<ApiError>);
    let mut loading = use_future(move || async move {
        problem.set(None);
        match refresh().await {
            Err(error) if !ended(&error) => problem.set(Some(error)),
            _ => {}
        }
    });
    match (account.user(), &*problem.read()) {
        (Some(user), _) => match built() {
            Some(built) => rsx! { Open { user, built, onchange } },
            // nothing can be saved over it either
            None => rsx! { Problem { text: words.tr("Could not load list") } },
        },
        (None, Some(error)) => rsx! {
            Retry { text: words.error(error), onretry: move |()| loading.restart() }
        },
        (None, None) => rsx! { Loading {} },
    }
}

#[component]
fn Open(user: User, built: Vec<Custom>, onchange: EventHandler) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let active = use_active();
    let id = active.as_ref().and_then(|active| active.id);
    let is_empty = built.is_empty();
    rsx! {
        if let Some(active) = active {
            Using { name: name_of(&active, words) }
        }
        if !user.is_premium {
            div { class: "themes-part", Locked { line: words.tr("Building new custom themes is a Premium feature. Existing ones still apply.") } }
        }
        for theme in built {
            Item { key: "{theme.id:?}", active: theme.id.is_some() && theme.id == id, theme, onchange }
        }
        if is_empty {
            Nothing { premium: user.is_premium }
        }
        if user.is_premium {
            button { class: "themes-new", r#type: "button", aria_label: words.tr("New theme"),
                onclick: move |_| nav.go(Screen::ThemeBuilder(None)),
                Icon { symbol: Symbol::Add }
            }
        }
    }
}

/// Which built theme is on, and the way back to the app's own.
#[component]
fn Using(name: String) -> Element {
    let words = use_words();
    let line = fill(words.tr(USING), &[("label", &name)]);
    rsx! {
        div { class: "themes-part themes-using",
            Icon { symbol: Symbol::Check, size: 18 }
            span { {line} }
            button { class: "text", r#type: "button", onclick: move |_| switch_back(),
                Icon { symbol: Symbol::Undo, size: 18 }
                {words.tr("Switch back")}
            }
        }
    }
}

#[component]
fn Nothing(premium: bool) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    rsx! {
        div { class: "message",
            Icon { symbol: Symbol::PaletteOutline, size: 32 }
            span { {words.tr("No custom themes yet.")} }
            if premium {
                button { class: "tonal", r#type: "button", onclick: move |_| nav.go(Screen::ThemeBuilder(None)),
                    {words.tr("New theme")}
                }
            }
        }
    }
}
