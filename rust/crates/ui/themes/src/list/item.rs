/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.583410
+ Revised: 	2026/12/28 07:30:17.152800
*/

//! One theme of the list.

use dioxus::prelude::*;
use renar_model_theme::Custom;
use renar_ui_shared::{Dialog, Icon, IconButton, Nav, Screen, Symbol, Theme, use_words};

use super::delete::Delete;
use super::fingerprint::Fingerprint;
use super::share::Share;
use crate::store::{apply, name_of};

/// What was opened over the list.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Over {
    Nothing,
    Menu,
    Share,
    Delete,
}

/// The theme; a press puts it on, unless it is `active` already.
#[component]
pub fn Item(theme: Custom, active: bool, onchange: EventHandler) -> Element {
    let words = use_words();
    let mut over = use_signal(|| Over::Nothing);
    let close = move |()| over.set(Over::Nothing);
    let pressed = theme.clone();
    rsx! {
        div { class: if active { "themes-item themes-on" } else { "themes-item" },
            button { class: "themes-apply", r#type: "button", aria_pressed: active, disabled: active,
                title: (!active).then(|| words.tr("Apply")), onclick: move |_| apply(Theme::Custom(Box::new(pressed.clone()))),
                Fingerprint { theme: theme.clone() }
                strong { dir: "auto", {name_of(&theme, words)} }
                Icon { symbol: if active { Symbol::Check } else { Symbol::Circle }, size: 20 }
            }
            IconButton { symbol: Symbol::More, label: "More options", of: name_of(&theme, words), onclick: move |_| over.set(Over::Menu) }
        }
        match over() {
            Over::Nothing => rsx! {},
            Over::Menu => rsx! { Menu { theme, onpick: move |picked: Over| over.set(picked) } },
            Over::Share => rsx! { Share { theme, onclose: close } },
            Over::Delete => rsx! { Delete { theme, active, onchange, onclose: close } },
        }
    }
}

#[component]
fn Menu(theme: Custom, onpick: EventHandler<Over>) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let id = theme.id;
    let edit = move |_: MouseEvent| {
        onpick.call(Over::Nothing);
        nav.go(Screen::ThemeBuilder(id));
    };
    rsx! {
        Dialog { title: name_of(&theme, words), onclose: move |()| onpick.call(Over::Nothing), actions: rsx! {},
            div { class: "options",
                button { r#type: "button", onclick: edit,
                    Icon { symbol: Symbol::Edit }
                    span { {words.tr("Edit")} }
                }
                button { r#type: "button", onclick: move |_| onpick.call(Over::Share),
                    Icon { symbol: Symbol::Share }
                    span { {words.tr("Share")} }
                }
                button { class: "themes-danger", r#type: "button", onclick: move |_| onpick.call(Over::Delete),
                    Icon { symbol: Symbol::Delete }
                    span { {words.tr("Delete")} }
                }
            }
        }
    }
}
