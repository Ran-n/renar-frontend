/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.124156
+ Revised: 	2026/12/25 15:42:57.669392
*/

//! The filters over the list: the kind of title, and where the reader is with it.

use dioxus::prelude::*;
use renar_model_api::{Kind, Status};
use renar_platform_api::UpcomingFilter;
use renar_ui_shared::{Icon, Symbol, use_words};

use crate::filters::KINDS;
use crate::store::Upcoming;

/// All, films, series.
#[component]
pub fn Tabs() -> Element {
    let upcoming = use_context::<Upcoming>();
    let words = use_words();
    let filter = *upcoming.filter.read();
    rsx! {
        div { class: "tabs", role: "tablist",
            for kind in KINDS {
                button {
                    key: "{kind.map_or(\"all\", Kind::wire)}", role: "tab", aria_selected: filter.kind == kind,
                    class: if filter.kind == kind { "on" },
                    onclick: move |_| upcoming.pick(UpcomingFilter { kind, ..filter }),
                    match kind {
                        Some(Kind::Film) => rsx! { Icon { symbol: Symbol::Film } {words.tr("Films")} },
                        Some(_) => rsx! { Icon { symbol: Symbol::Tv } {words.tr("TV Shows")} },
                        None => rsx! { Icon { symbol: Symbol::All } {words.tr("All")} },
                    }
                }
            }
        }
    }
}

/// The status filter.
#[component]
pub fn Chips() -> Element {
    let upcoming = use_context::<Upcoming>();
    let words = use_words();
    let filter = *upcoming.filter.read();
    let chips = std::iter::once(None).chain(Status::FILTERS.map(Some));
    rsx! {
        div { class: "chips sideways",
            for status in chips {
                button {
                    key: "{status.map_or(\"all\", Status::wire)}", aria_pressed: filter.status == status,
                    class: if filter.status == status { "on" },
                    onclick: move |_| upcoming.pick(UpcomingFilter { status, ..filter }),
                    {words.tr(status.map_or("All", Status::label))}
                }
            }
        }
    }
}
