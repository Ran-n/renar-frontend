/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:30.057722
+ Revised: 	2026/12/28 07:30:13.725898
*/

//! The three styles side by side. Pressing one only looks at it, locked or not; the dot in its corner is what makes it
//! the account's, so comparing them writes nothing.

use dioxus::prelude::*;
use renar_ui_shared::{Icon, Nav, Screen, Symbol, said_of, use_words};

use super::choices::Choices;
use super::frame::Crown;
use super::style_screen::shown_style;
use crate::progress::ProgressStyle;

const fn symbol(style: ProgressStyle) -> Symbol {
    match style {
        ProgressStyle::Rings => Symbol::Donut,
        ProgressStyle::Capsule => Symbol::StackedBars,
        ProgressStyle::Chips => Symbol::Percent,
    }
}

/// The row of styles.
#[component]
pub fn StyleChips(choices: Choices, has_premium: bool) -> Element {
    let words = use_words();
    rsx! {
        div { class: "home-styles", role: "radiogroup", aria_label: words.tr("Home progress style"),
            for style in ProgressStyle::ALL {
                Chip { key: "{style.wire()}", choices, style, is_locked: style.needs_premium() && !has_premium }
            }
        }
    }
}

#[component]
fn Chip(choices: Choices, style: ProgressStyle, is_locked: bool) -> Element {
    let words = use_words();
    let mut looked_at = choices.looked_at;
    let is_shown = shown_style(choices) == style;
    rsx! {
        div { class: if is_shown { "home-style shown" } else { "home-style" },
            button { class: "home-look", r#type: "button", aria_pressed: is_shown, onclick: move |_| looked_at.set(Some(style)),
                Icon { symbol: symbol(style), size: 22 }
                {words.tr(style.label())}
            }
            Corner { choices, style, is_locked }
        }
    }
}

/// What makes the style the account's, or the way to premium.
#[component]
fn Corner(choices: Choices, style: ProgressStyle, is_locked: bool) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let is_default = *choices.style.read().confirmed() == style;
    if is_locked {
        let needs = words.tr("Requires Premium");
        return rsx! {
            button { class: "home-corner", r#type: "button", aria_label: said_of(needs, words.tr(style.label())), title: needs, onclick: move |_| nav.go(Screen::Premium),
                Crown { size: 15 }
            }
        };
    }
    let name = words.tr("Set as default");
    rsx! {
        button {
            class: if is_default { "home-corner default" } else { "home-corner" }, r#type: "button", role: "radio",
            aria_label: said_of(name, words.tr(style.label())), aria_checked: is_default, title: (!is_default).then_some(name),
            onclick: move |_| if !is_default { choices.pick_style(style) },
            Icon { symbol: if is_default { Symbol::RadioOn } else { Symbol::Circle }, size: 18 }
        }
    }
}
