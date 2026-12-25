/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.838327
+ Revised: 	2026/12/25 02:50:45.838327
*/

//! Premium: whether the account has it, what it gives, and what it lets a reader change here.

mod background;
mod benefits;
mod style;
mod verification;

use dioxus::prelude::*;
use renar_model_api::User;
use renar_ui_profile::Retry;
use renar_ui_shared::{Loading, use_words};

use crate::page::Page;
use crate::palette::{Ready, use_palette};
use background::Background;
use benefits::Status;
use style::{Preview, Style};
use verification::Verification;

/// The account's premium. Without it there is only what it would give.
#[component]
pub fn PremiumScreen() -> Element {
    let words = use_words();
    let palette = use_palette();
    let body = match palette.ready() {
        Ready::Waiting => rsx! { Loading {} },
        Ready::Failed(error) => rsx! {
            Retry { text: words.error(&error), onretry: move |()| palette.load() }
        },
        Ready::Open(user, colours) => rsx! { Everything { user: *user, colours } },
    };
    rsx! {
        Page { title: words.tr("Premium"), {body} }
    }
}

#[component]
fn Everything(user: User, colours: Vec<String>) -> Element {
    rsx! {
        Status { user: user.clone() }
        if user.is_premium {
            Preview { user: user.clone() }
            Style { user: user.clone(), colours }
            Background { user: user.clone() }
            Verification { user }
        }
    }
}

/// A card named `label`, a text to translate.
#[component]
pub fn Part(label: &'static str, children: Element) -> Element {
    let words = use_words();
    rsx! {
        section { class: "themes-part",
            h2 { {words.tr(label)} }
            {children}
        }
    }
}
