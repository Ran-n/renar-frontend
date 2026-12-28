/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.179189
+ Revised: 	2026/12/28 07:30:16.912789
*/

//! Building a theme: one colour that everything comes from, and any other the reader wants of their own.

mod base;
mod draft;
mod extra;
mod preview;

use dioxus::prelude::*;
use renar_platform_settings::Settings;
use renar_ui_profile::Retry;
use renar_ui_shared::{Icon, Loading, Symbol, use_words};

use crate::locked::Locked;
use crate::page::Page;
use crate::palette::{Ready, use_palette};
use crate::store::theme;
use base::Base;
use draft::{Draft, use_draft};

pub use draft::forget;
use extra::{Accents, Roles};
use preview::Preview;

/// Builds a new theme, or changes the one numbered `id`.
#[component]
pub fn ThemeBuilderScreen(id: Option<i64>) -> Element {
    let words = use_words();
    let settings = use_context::<Settings>();
    let edited = use_hook(|| id.and_then(|id| theme(&settings, id)));
    let title = if edited.is_some() {
        words.tr("Edit theme")
    } else {
        words.tr("New custom theme")
    };
    let palette = use_palette();
    let draft = use_draft(edited);
    let body = match palette.ready() {
        Ready::Waiting => rsx! { Loading {} },
        Ready::Failed(error) => rsx! {
            Retry { text: words.error(&error), onretry: move |()| palette.load() }
        },
        Ready::Open(user, _) if !user.is_premium => rsx! {
            Locked { line: words.tr("Building custom themes is a Premium feature.") }
        },
        Ready::Open(_, colours) => rsx! { Builder { draft, colours } },
    };
    rsx! {
        Page { title, {body} }
    }
}

#[component]
fn Builder(draft: Draft, colours: Vec<String>) -> Element {
    let words = use_words();
    rsx! {
        Name { draft }
        Preview { draft }
        Base { draft, colours: colours.clone() }
        Roles { draft, colours: colours.clone() }
        Accents { draft, colours }
        button { class: "themes-save", r#type: "button", disabled: (draft.saved)(), onclick: move |_| draft.save(),
            Icon { symbol: Symbol::Save, size: 18 }
            {words.tr("Save theme")}
        }
    }
}

#[component]
fn Name(draft: Draft) -> Element {
    let words = use_words();
    let mut name = draft.name;
    let start = use_hook(|| name.peek().clone());
    let is_new = draft.is_new();
    rsx! {
        label { class: "field themes-name",
            span { {words.tr("Name")} }
            input { r#type: "text", dir: "auto", maxlength: "40", autocomplete: "off", initial_value: start,
                oninput: move |event| name.set(event.value()),
                onmounted: move |field| async move {
                    if is_new {
                        // a field that can't take the cursor still works
                        drop(field.set_focus(true).await);
                    }
                },
            }
        }
        if (draft.unnamed)() {
            p { class: "profile-wrong", role: "alert", {words.tr("Required")} }
        }
    }
}
