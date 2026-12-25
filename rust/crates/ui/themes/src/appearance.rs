/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.014859
+ Revised: 	2026/12/25 02:50:45.014859
*/

//! The colours of the statuses and of the countdowns, which premium lets a reader choose.

mod picks;
mod pills;
mod statuses;

use dioxus::prelude::*;
use renar_model_api::User;
use renar_platform_settings::Settings;
use renar_ui_profile::Retry;
use renar_ui_shared::{Account, Icon, Loading, Symbol, use_words};

use crate::page::Page;
use crate::palette::{Ready, use_palette};
use picks::use_picks;
use pills::Pills;
use statuses::Statuses;

/// Which half is open, by account: 0 or 1.
const TAB: &str = "renar.appearance.tab";

/// A half of the screen.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Tab {
    Statuses,
    Pills,
}

/// Where account `user` keeps the half left open.
fn key(user: Option<i64>) -> String {
    user.map_or_else(|| TAB.to_owned(), |user| format!("{TAB}.{user}"))
}

fn saved(settings: &Settings, user: Option<i64>) -> Tab {
    if settings.get::<i64>(&key(user)) == Some(1) {
        Tab::Pills
    } else {
        Tab::Statuses
    }
}

/// The colours, in two halves.
#[component]
pub fn AppearanceColorsScreen() -> Element {
    let words = use_words();
    let settings = use_context::<Settings>();
    let reader = use_context::<Account>().user().map(|user| user.id);
    let mut tab = use_signal(|| saved(&settings, reader));
    let palette = use_palette();
    let open = move |picked: Tab| {
        tab.set(picked);
        settings.set(&key(reader), &i64::from(picked == Tab::Pills));
    };
    let body = match palette.ready() {
        Ready::Waiting => rsx! { Loading {} },
        Ready::Failed(error) => rsx! {
            Retry { text: words.error(&error), onretry: move |()| palette.load() }
        },
        Ready::Open(user, colours) => rsx! { Half { tab: tab(), user: *user, colours } },
    };
    rsx! {
        Page { title: words.tr("Colors & styles"),
            Tabs { tab: tab(), onpick: open }
            {body}
        }
    }
}

#[component]
fn Tabs(tab: Tab, onpick: EventHandler<Tab>) -> Element {
    let words = use_words();
    let tabs = [
        (Tab::Statuses, Symbol::Colours, words.tr("Status colors")),
        (Tab::Pills, Symbol::Label, words.tr("Pill colors")),
    ];
    rsx! {
        div { class: "tabs themes-tabs", role: "tablist",
            for (one , symbol , label) in tabs {
                button { key: "{label}", r#type: "button", role: "tab", aria_selected: one == tab,
                    class: if one == tab { "on" }, onclick: move |_| onpick.call(one),
                    Icon { symbol }
                    span { {label} }
                }
            }
        }
    }
}

#[component]
fn Half(tab: Tab, user: User, colours: Vec<String>) -> Element {
    let picks = use_picks();
    match tab {
        Tab::Statuses => rsx! { Statuses { user, colours, picks } },
        Tab::Pills => rsx! { Pills { user, colours, picks } },
    }
}

#[cfg(test)]
mod tests {
    use renar_platform_settings::Settings;

    use super::{Tab, key, saved};

    #[test]
    fn each_account_finds_the_half_it_left_open() {
        let settings = Settings::default();
        settings.set(&key(Some(1)), &1);
        assert_eq!(saved(&settings, Some(1)), Tab::Pills);
        assert_eq!(saved(&settings, Some(2)), Tab::Statuses);
        assert_eq!(key(Some(1)), "renar.appearance.tab.1");
    }
}
