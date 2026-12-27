/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.968813
+ Revised: 	2026/12/27 23:47:12.419513
*/

//! What the reader has done with the title: its status, rewatches, dates and progress; or adding it.

mod add;
mod own;

use dioxus::prelude::*;
use renar_model_api::Status;
use renar_ui_shared::{Icon, Symbol, Toasts, use_words};
use renar_ui_talk::Failure;

use crate::facts::{is_web, statuses};
use crate::page::{Page, use_this_page};
use add::Add;
use own::Own;
pub use own::again_text;

/// The reader's part of the page. Until it is known whether the title is in the library its place stays empty.
#[component]
pub fn Tracking() -> Element {
    let words = use_words();
    let page = use_this_page();
    let problem = page.problem.read().as_ref().map(|error| words.error(error));
    let owned = page.entry.read().is_some();
    let settled = (page.settled)();
    rsx! {
        if let Some(text) = problem {
            Failure { text, onretry: move |()| page.load() }
        } else if owned {
            Own {}
        } else if settled {
            Add {}
        } else {
            div { class: "title-waiting" }
        }
    }
}

impl Page {
    /// The catalog's word for whether the series goes on; the caller is redrawn when it comes.
    fn show_status(self) -> Option<String> {
        let (details, entry) = (self.details.read(), self.entry.read());
        let of_details = details
            .came()
            .and_then(|details| details.show_status.clone());
        of_details.or_else(|| entry.as_ref().and_then(|entry| entry.show_status.clone()))
    }
}

/// The statuses the title can be given, with `chosen` picked. Another `round` puts the picker back to `chosen`.
#[component]
fn StatusPicker(
    chosen: Status,
    owned: bool,
    #[props(default)] round: u32,
    #[props(default)] disabled: bool,
    onpick: EventHandler<Status>,
) -> Element {
    let words = use_words();
    let page = use_this_page();
    let word = page.show_status();
    let options = statuses(page.kind(), word.as_deref(), owned.then_some(chosen));
    let picked = options.clone();
    let pick = use_callback(move |event: Event<FormData>| {
        let status = event
            .value()
            .parse::<usize>()
            .ok()
            .and_then(|at| picked.get(at).copied());
        if let Some(status) = status.filter(|&status| status != chosen || !owned) {
            onpick.call(status);
        }
    });
    rsx! {
        label { class: "title-select title-status",
            span { {words.tr("Status")} }
            for round in [round] {
                select { key: "{round}", disabled, onchange: move |event| pick.call(event),
                    for (at , status) in options.iter().copied().enumerate() {
                        option { key: "{at}", value: "{at}", selected: status == chosen, {words.tr(status.label())} }
                    }
                }
            }
        }
    }
}

/// The reader's own link for the title. The page hands a web address to the system's browser; any other is refused.
#[component]
fn OpenLink() -> Element {
    let words = use_words();
    let toasts = use_context::<Toasts>();
    let page = use_this_page();
    let url = page
        .entry
        .read()
        .as_ref()
        .and_then(|entry| entry.url.clone())
        .filter(|url| !url.is_empty());
    let name = words.tr("Open link");
    let Some(url) = url else { return rsx! {} };
    if is_web(&url) {
        return rsx! {
            a { class: "icon-button", href: url, title: name, aria_label: name, Icon { symbol: Symbol::Open } }
        };
    }
    rsx! {
        button { class: "icon-button", r#type: "button", title: name, aria_label: name,
            onclick: move |_| {
                tracing::warn!("refused to open a link that isn't a web address");
                toasts.complain(words.tr("Something went wrong"));
            },
            Icon { symbol: Symbol::Open }
        }
    }
}
