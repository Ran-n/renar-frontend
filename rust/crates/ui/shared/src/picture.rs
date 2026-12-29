/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:13.757617
+ Revised: 	2026/12/29 20:30:02.971386
*/

//! A picture from the server over the icon that stands in for it.

use dioxus::prelude::*;
use renar_model_api::Kind;

use crate::{Icon, Symbol};

/// Where the page asks for the server's pictures; the app answers from the device or the server (`Pictures`).
pub const PICTURES: &str = "pictures";

/// Where the page loads the server's picture at `path` from. In a browser that is the server itself: the browser's own
/// cache keeps what was shown.
#[must_use]
pub fn picture_src(path: &str) -> String {
    #[cfg(target_family = "wasm")]
    {
        let server = consume_context::<renar_platform_api::Api>().address();
        format!("{server}{path}")
    }
    #[cfg(not(target_family = "wasm"))]
    format!("/{PICTURES}{path}")
}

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
                img { src: picture_src(&path), "data-path": "{path}", alt: "", loading: "lazy", decoding: "async", draggable: false }
            }
        }
    }
}
