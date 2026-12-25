/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.729013
+ Revised: 	2026/12/25 02:50:46.729013
*/

//! Changing a poster, a backdrop or an episode's picture: one of the catalog's, or the reader's own. Premium's.

mod change;
mod texts;

use dioxus::prelude::*;
use renar_model_api::Artwork;
use renar_ui_shared::{
    Account, Dialog, Icon, Loading, Nav, Picture, Problem, Screen, Symbol, use_words,
};

use crate::history::Spot;
use crate::page::{Answer, use_this_page};
use change::{Pick, Picking, use_picking};
use texts::Texts;

/// Which picture.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Frame {
    Poster,
    Backdrop,
    Still(Spot),
}

/// The dialog, or for a reader without premium what it is.
#[component]
pub fn PickPicture(frame: Frame) -> Element {
    let premium = use_context::<Account>()
        .user()
        .is_some_and(|user| user.is_premium);
    if premium {
        rsx! { Picker { frame } }
    } else {
        rsx! { Locked { frame } }
    }
}

#[component]
fn Locked(frame: Frame) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let page = use_this_page();
    let texts = Texts::of(frame);
    rsx! {
        Dialog { title: words.tr(texts.locked), onclose: move |()| page.close(),
            actions: rsx! {
                button { class: "text", r#type: "button", onclick: move |_| page.close(), {words.tr("Close")} }
                button { class: "text", r#type: "button",
                    onclick: move |_| {
                        page.close();
                        nav.go(Screen::Premium);
                    },
                    {words.tr("About premium")}
                }
            },
            p { {words.tr(texts.why)} }
        }
    }
}

#[component]
fn Picker(frame: Frame) -> Element {
    let words = use_words();
    let texts = Texts::of(frame);
    let picking = use_picking(frame);
    let busy = (picking.busy)();
    rsx! {
        Dialog { title: words.tr(texts.change), onclose: move |()| picking.close(),
            actions: rsx! {
                button { class: "text", r#type: "button", disabled: busy, onclick: move |_| picking.close(), {words.tr("Close")} }
            },
            Choices { picking }
            if busy {
                p { class: "dim", role: "status", {words.tr("Applying…")} }
            } else if !picking.problem.read().is_empty() {
                Problem { text: (picking.problem)() }
            }
            if picking.page.title_id().is_some() {
                Official { picking }
            }
        }
    }
}

/// The reader's own file, and back to the catalog's own choice.
#[component]
fn Choices(picking: Picking) -> Element {
    let words = use_words();
    let busy = (picking.busy)();
    let texts = Texts::of(picking.frame);
    rsx! {
        div { class: "title-choices",
            if !matches!(picking.frame, Frame::Still(_)) {
                button { class: "title-outlined", r#type: "button", disabled: busy, onclick: move |_| picking.upload(),
                    Icon { symbol: Symbol::Upload, size: 18 }
                    {words.tr("Upload image")}
                }
            }
            if picking.has_own() {
                button { class: "title-outlined", r#type: "button", disabled: busy, onclick: move |_| picking.apply(Pick::Default),
                    Icon { symbol: Symbol::Restore, size: 18 }
                    {words.tr(texts.restore)}
                }
            }
        }
    }
}

/// The catalog's pictures, with the one in use marked.
#[component]
fn Official(picking: Picking) -> Element {
    let words = use_words();
    let texts = Texts::of(picking.frame);
    let is_poster = picking.frame == Frame::Poster;
    let current = picking.current();
    rsx! {
        match &*picking.art.read() {
            Answer::Waiting => rsx! { div { class: "title-list", Loading {} } },
            Answer::Failed => rsx! { p { class: "title-danger", role: "alert", {words.tr(texts.failed)} } },
            Answer::Came(art) if !art.is_empty() => rsx! {
                h3 { {words.tr(texts.official)} }
                div { class: if is_poster { "title-art title-posters" } else { "title-art" },
                    for artwork in art {
                        Tile { key: "{artwork.artwork_id}", picking, artwork: artwork.clone(),
                            is_current: current.as_ref() == Some(&artwork.artwork_id),
                        }
                    }
                }
            },
            Answer::Came(_) | Answer::Nothing => rsx! { p { class: "dim", {words.tr(texts.none)} } },
        }
    }
}

#[component]
fn Tile(picking: Picking, artwork: Artwork, is_current: bool) -> Element {
    let words = use_words();
    let id = artwork.artwork_id;
    let name = words.tr(Texts::of(picking.frame).change);
    rsx! {
        button { r#type: "button", aria_label: name, aria_pressed: is_current, disabled: is_current || (picking.busy)(),
            onclick: move |_| picking.apply(Pick::Official(id.clone())),
            div { class: "title-tile", Picture { path: artwork.preview_url.clone(), fallback: Symbol::Image } }
            if is_current {
                span { class: "title-current", Icon { symbol: Symbol::Check, size: 18 } }
            }
        }
    }
}
