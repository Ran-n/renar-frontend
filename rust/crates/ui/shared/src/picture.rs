/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:13.757617
+ Revised: 	2026/12/24 09:41:13.757617
*/

//! A picture from the server over the icon that stands in for it.

use dioxus::prelude::*;
use renar_model_library::Kind;
use renar_platform_api::Api;

use crate::{Icon, Symbol};

/// The icon that stands for a kind of title.
#[must_use]
pub const fn symbol_of(kind: Kind) -> Symbol {
    match kind {
        Kind::Film => Symbol::Film,
        Kind::TvShow => Symbol::Tv,
        Kind::Book => Symbol::Book,
    }
}

/// Fills its box with the picture at `path`; `fallback` shows until it has loaded, or if it never does.
#[component]
pub fn Picture(path: Option<String>, fallback: Symbol) -> Element {
    rsx! {
        div { class: "picture",
            Icon { symbol: fallback, size: 32 }
            if let Some(path) = path {
                img { src: Api::picture(&path), alt: "", loading: "lazy", decoding: "async", draggable: false }
            }
        }
    }
}
