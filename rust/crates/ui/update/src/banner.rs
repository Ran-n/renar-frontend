/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:28.844793
+ Revised: 	2026/12/25 14:19:28.844793
*/

//! The banner at the foot of the screen while an update is on offer. Unlike a toast it stays until its ✕: Update
//! downloads in place, the banner shows how far it is, then the verified file goes to the installer.

use dioxus::prelude::*;
use renar_platform_update::State;
use renar_ui_shared::{IconButton, MARK, Symbol, use_words};

use crate::notes::Notes;
use crate::state::{Runs, Updates};
use crate::wording::{
    Desk, RELEASES_PAGE, available_text, clock, downloading_text, ready_text, status_text,
    stopped_text, stopped_title,
};

/// The banner, drawn above every screen, the signed-out ones too: a reader who can't sign in can still update.
#[component]
pub fn UpdateBanner() -> Element {
    let updates = use_context::<Updates>();
    if let Some(version) = updates.stopped_setup() {
        return rsx! { Stopped { version } };
    }
    if !updates.banner() {
        return rsx! {};
    }
    rsx! {
        div { class: "update-banner", role: "status",
            Lines {}
            Action {}
            IconButton { symbol: Symbol::Clear, label: "Close", onclick: move |_| updates.close() }
        }
        if (updates.notes)() {
            Notes {}
        }
    }
}

/// The word that the last setup stopped before it finished, and the way to the releases' page.
#[component]
fn Stopped(version: String) -> Element {
    let updates = use_context::<Updates>();
    let lang = use_words().lang();
    rsx! {
        div { class: "update-banner", role: "status",
            div { class: "update-lines",
                strong { {stopped_title(&version, lang)} }
                small { {stopped_text(lang)} }
            }
            a { class: "update-go", href: RELEASES_PAGE, {lang.tr("Releases")} }
            IconButton { symbol: Symbol::Clear, label: "Close", onclick: move |_| updates.close_stopped() }
        }
    }
}

/// The title, the line under it, and the way to the release's notes.
#[component]
fn Lines() -> Element {
    let updates = use_context::<Updates>();
    let lang = use_words().lang();
    let snapshot = updates.snapshot.read();
    let Some(offer) = &snapshot.offer else {
        return rsx! {};
    };
    let status = match ((updates.copy)(), snapshot.state) {
        (_, State::Downloading) => downloading_text(snapshot.percent, lang),
        (Runs::Phone, State::Ready) => ready_text(lang).to_owned(),
        (Runs::Computer, State::Ready | State::Installing) => {
            let answered = snapshot.answered.map(clock);
            status_text(
                &snapshot,
                Desk {
                    skipped: None,
                    answered: answered.as_deref(),
                },
                lang,
            )
        }
        _ => String::new(),
    };
    let mut notes = updates.notes;
    rsx! {
        div { class: "update-lines",
            strong { {available_text(&offer.version, lang)} }
            if !status.is_empty() {
                small { {status} }
            }
            if offer.notes.is_some() {
                button { class: "text update-details", r#type: "button", onclick: move |_| notes.set(true),
                    {lang.tr("Details")}
                }
            }
        }
    }
}

/// What the banner's button does next.
#[component]
fn Action() -> Element {
    let updates = use_context::<Updates>();
    let lang = use_words().lang();
    let state = updates.snapshot.read().state;
    let label = match ((updates.copy)(), state) {
        (_, State::Downloading) => {
            return rsx! { span { class: "update-working working", role: "progressbar", dangerous_inner_html: MARK } };
        }
        (_, State::Installing | State::Idle) => return rsx! {},
        (Runs::Computer, State::Ready) => lang.tr("Update and restart"),
        _ => lang.tr("Update"),
    };
    rsx! {
        button { class: "update-go", r#type: "button", onclick: move |_| updates.update(), {label} }
    }
}
