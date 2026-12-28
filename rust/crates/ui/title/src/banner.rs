/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.199123
+ Revised: 	2026/12/28 07:30:17.412171
*/

//! The top of the page: the backdrop with the poster and the name over it.

use dioxus::prelude::*;
use renar_platform_api::{PictureSize, sized};
use renar_ui_shared::{Icon, Picture, Symbol, symbol_of, use_words};

use crate::asks::Ask;
use crate::page::{Answer, use_this_page};
use crate::pictures::Frame;

/// The size a backdrop is drawn in, and a poster is opened in.
const WIDE: PictureSize = PictureSize("w780");
/// The size a backdrop is opened in.
const WIDEST: PictureSize = PictureSize("w1280");

/// The small round button on a picture that changes it.
#[component]
pub fn EditPicture(label: &'static str, frame: Frame) -> Element {
    let words = use_words();
    let page = use_this_page();
    rsx! {
        button { class: "title-edit", r#type: "button", title: words.tr(label), aria_label: words.tr(label),
            onclick: move |event| {
                event.stop_propagation();
                page.open(Ask::Picture(frame));
            },
            span { Icon { symbol: Symbol::Image, size: 13 } }
        }
    }
}

/// The backdrop, the poster and the name. A title without a backdrop has them side by side, unless it is the reader's:
/// then the empty banner is where they add one.
#[component]
pub fn Banner() -> Element {
    let page = use_this_page();
    let entry = page.entry.read();
    let details = page.details.read();
    let known = details.came();
    let backdrop = entry.as_ref().and_then(|entry| entry.backdrop_url.clone());
    let backdrop = backdrop.or_else(|| known.and_then(|details| details.backdrop_url.clone()));
    let owned = entry.is_some();
    // room is kept until it is known that there is none, so that the page doesn't jump
    let is_wide = backdrop.is_some() || owned || *details == Answer::Waiting;
    if !is_wide {
        return rsx! {
            div { class: "title-side",
                Poster {}
                Name {}
            }
        };
    }
    let class = if backdrop.is_some() {
        "banner"
    } else {
        "banner title-bare"
    };
    rsx! {
        div { class,
            if let Some(backdrop) = backdrop {
                Backdrop { path: backdrop }
            } else {
                Icon { symbol: Symbol::Film, size: 40 }
            }
            div { class: "front",
                Poster {}
                Name {}
            }
            if owned {
                EditPicture { label: "Change backdrop", frame: Frame::Backdrop }
            }
        }
    }
}

#[component]
fn Backdrop(path: String) -> Element {
    let page = use_this_page();
    let drawn = sized(&path, WIDE).into_owned();
    rsx! {
        Picture { path: drawn, fallback: Symbol::Film }
        button { class: "shade title-zoom", r#type: "button", aria_label: page.shown_name(),
            onclick: move |_| page.open(Ask::Zoom(sized(&path, WIDEST).into_owned())),
        }
    }
}

#[component]
fn Poster() -> Element {
    let page = use_this_page();
    let entry = page.entry.read();
    let own = entry.as_ref().and_then(|entry| entry.poster_url.clone());
    let known = own.or_else(|| page.opening.read().poster.clone());
    let path = known.or_else(|| {
        page.details
            .read()
            .came()
            .and_then(|details| details.poster_url.clone())
    });
    let large = path.as_ref().map(|path| sized(path, WIDE).into_owned());
    rsx! {
        div { class: "poster",
            Picture { path, fallback: symbol_of(page.kind()) }
            if let Some(large) = large {
                button { class: "title-zoom", r#type: "button", aria_label: page.shown_name(),
                    onclick: move |_| page.open(Ask::Zoom(large.clone())),
                }
            }
            if entry.is_some() {
                EditPicture { label: "Change poster", frame: Frame::Poster }
            }
        }
    }
}

#[component]
fn Name() -> Element {
    let page = use_this_page();
    let own = page.entry.read().as_ref().and_then(|entry| entry.year);
    let year = own.or_else(|| page.details.read().came().and_then(|details| details.year));
    let year = year.map(|year| format!(" ({year})")).unwrap_or_default();
    let name = page.shown_name();
    rsx! { h2 { class: "title-name", dir: "auto", "{name}{year}" } }
}
