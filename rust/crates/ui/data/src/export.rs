/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.819695
+ Revised: 	2026/12/28 08:39:23.614516
*/

//! A copy of everything the account holds.

mod download;
mod job;
mod state;

use dioxus::prelude::*;
use renar_ui_shared::{Icon, Loading, Symbol, use_words};

use crate::parts::Page;
use job::{Job, use_job};
use state::{Action, Shown, Stage};

/// Asks for the copy, follows it while the server makes it, and downloads it.
#[component]
pub fn ExportScreen() -> Element {
    let words = use_words();
    let job = use_job();
    rsx! {
        Page { title: "Export your data", symbol: Symbol::Download,
            p { class: "dim data-narrow", {words.tr("A full copy of everything Renar knows about your account, ready to download.")} }
            Contents {}
            p { class: "data-terms data-narrow",
                {words.tr("Available to every account. A fresh export can be requested every 7 days (1 day for premium). Premium never changes whether you can export, only how often and how quickly.")}
            }
            Buttons { job }
            Status { shown: (job.shown)() }
        }
    }
}

/// What the copy holds.
#[component]
fn Contents() -> Element {
    let words = use_words();
    let parts = [
        (Symbol::Tune, words.tr("Profile settings")),
        (Symbol::LibraryOutline, words.tr("Library")),
        (Symbol::Chat, words.tr("Comments")),
        (Symbol::People, words.tr("Followers")),
    ];
    rsx! {
        ul { class: "data-contents data-narrow",
            for (symbol , part) in parts {
                li { key: "{part}", Icon { symbol, size: 15 } {part} }
            }
        }
    }
}

#[component]
fn Buttons(job: Job) -> Element {
    let words = use_words();
    let action = (job.action)();
    let (symbol, label) = match action {
        Action::Request => (Symbol::Download, words.tr("Request export")),
        Action::Retry => (Symbol::Download, words.tr("Retry export")),
        Action::Look => (Symbol::Sync, words.tr("Try again")),
        Action::Download => (Symbol::Save, words.tr("Download")),
    };
    let busy = (job.busy)();
    rsx! {
        button { class: "primary data-main", r#type: "button", aria_label: label, title: label,
            disabled: !job.can_act(),
            onclick: move |_| match action {
                Action::Request | Action::Retry => job.request(),
                Action::Look => job.look(),
                Action::Download => job.download(),
            },
            Icon { symbol }
        }
        if (job.renewable)() {
            button { class: "text", r#type: "button", disabled: busy, onclick: move |_| job.request(),
                {words.tr("Request a new export")}
            }
        }
    }
}

#[component]
fn Status(shown: Shown) -> Element {
    let (stage, line) = match shown {
        Shown::Loading => return rsx! { Loading {} },
        Shown::Nothing => return rsx! {},
        Shown::At(stage, line) => (stage, line),
    };
    let (symbol, class) = match stage {
        Stage::Queued => (Symbol::Clock, "data-status"),
        Stage::Processing => (Symbol::Sync, "data-status"),
        Stage::Ready => (Symbol::Check, "data-status"),
        Stage::Failed => (Symbol::Problem, "data-status data-failed"),
    };
    let is_moving = matches!(stage, Stage::Queued | Stage::Processing);
    rsx! {
        div { class: "{class} data-narrow", role: if stage == Stage::Failed { "alert" } else { "status" },
            Icon { symbol, size: 18 }
            div {
                {line}
                if is_moving {
                    div { class: "line data-endless", i {} }
                }
            }
        }
    }
}
