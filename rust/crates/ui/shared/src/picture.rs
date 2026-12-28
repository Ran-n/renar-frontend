/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:13.757617
+ Revised: 	2026/12/28 05:36:14.979506
*/

//! A picture from the server over the icon that stands in for it.

use dioxus::prelude::*;
use renar_model_api::Kind;

use crate::{Icon, Symbol};

/// Where the page asks for the server's pictures; the app answers from the device or the server (`Pictures`).
pub const PICTURES: &str = "pictures";

/// The icon that stands for a kind of title.
#[must_use]
pub const fn symbol_of(kind: Kind) -> Symbol {
    match kind {
        Kind::Film => Symbol::Film,
        Kind::TvShow => Symbol::Tv,
        Kind::Book => Symbol::Book,
        Kind::Unknown => Symbol::Image,
    }
}

/// Fills its box with the picture at `path`; `fallback` shows until it has loaded, or if it never does.
#[component]
pub fn Picture(path: Option<String>, fallback: Symbol) -> Element {
    rsx! {
        div { class: "picture",
            Icon { symbol: fallback, size: 32 }
            if let Some(path) = path {
                img { src: "/{PICTURES}{path}", "data-path": "{path}", alt: "", loading: "lazy", decoding: "async", draggable: false }
            }
        }
    }
}
