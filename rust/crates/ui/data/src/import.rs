/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.937508
+ Revised: 	2026/12/25 02:50:27.937508
*/

//! Importing a library from a file of another app, or a copy of Renar's own.

mod answers;
mod job;
mod kinds;
mod progress;
mod result;
mod sources;
mod state;

use dioxus::prelude::*;
use renar_ui_shared::{Icon, Symbol, use_words};

use crate::parts::Page;
use job::{Job, use_job};
use progress::Progress;
use result::Complete;
use sources::Sources;
use state::{Line, Phase};

/// Picks where the file is from, sends it, and follows the server until everything is in.
#[component]
pub fn ImportScreen() -> Element {
    let words = use_words();
    let job = use_job();
    let phase = job.phase.read().clone();
    if let Phase::Complete { kind, summary } = phase {
        return rsx! { Complete { kind, summary } };
    }
    rsx! {
        Page { title: "Import", symbol: Symbol::Inbox,
            p { class: "data-about data-narrow",
                {words.tr("Pick where your export is from below, then upload the file. Renar checks it matches before importing anything, so a wrong guess never overwrites your library.")}
            }
            if phase == Phase::Picking {
                Sources { job }
            }
            PickFile { job }
            match (job.line)() {
                Line::Nothing => rsx! {},
                Line::News(line) => rsx! { p { class: "data-line", role: "status", {line} } },
                Line::Wrong(why) => rsx! { p { class: "data-line data-wrong", role: "alert", {why} } },
            }
            if let Phase::Running(status) = phase {
                Progress { status }
            }
        }
    }
}

#[component]
fn PickFile(job: Job) -> Element {
    let words = use_words();
    let label = if job.chosen.read().is_some() {
        words.tr("Choose export file")
    } else {
        words.tr("Choose a source above first")
    };
    rsx! {
        button { class: "primary data-main", r#type: "button", aria_label: label, title: label, disabled: !job.can_pick(),
            onclick: move |_| job.pick(),
            Icon { symbol: Symbol::Upload }
        }
    }
}
