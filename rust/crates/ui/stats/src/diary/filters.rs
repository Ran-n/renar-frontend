/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:42.582971
+ Revised: 	2026/12/27 23:47:04.887400
*/

//! The controls over the diary: what kind, and between which days.

use dioxus::prelude::*;
use jiff::civil::Date;
use renar_model_api::DiaryKind;
use renar_ui_shared::{Icon, IconButton, Symbol, use_words};
use renar_ui_watch::{day_text, today};

use super::filter::{FIRST_DAY, Filter, is_half_typed, picked};

/// Everything, films, episodes, books.
#[component]
pub fn Kinds(filter: Filter, onchange: EventHandler<Filter>) -> Element {
    let words = use_words();
    let kinds = [
        (None, words.tr("All")),
        (Some(DiaryKind::Film), words.tr("Films")),
        (Some(DiaryKind::Episode), words.tr("Episodes")),
        (Some(DiaryKind::Book), words.tr("Books")),
    ];
    rsx! {
        div { class: "chips sideways",
            for (kind , name) in kinds {
                button { key: "{name}", r#type: "button", aria_pressed: filter.kind == kind,
                    class: if filter.kind == kind { "on" },
                    onclick: move |_| onchange.call(Filter { kind, ..filter }),
                    {name}
                }
            }
        }
    }
}

/// The first and the last day, and the way to clear both.
#[component]
pub fn Days(filter: Filter, onchange: EventHandler<Filter>) -> Element {
    rsx! {
        div { class: "stats-days",
            Day { symbol: Symbol::Day, label: "From", day: filter.since,
                onpick: move |day| onchange.call(filter.starting(day)),
            }
            Day { symbol: Symbol::Event, label: "To", day: filter.until,
                onpick: move |day| onchange.call(filter.ending(day)),
            }
            if filter.since.is_some() || filter.until.is_some() {
                IconButton { symbol: Symbol::Clear, label: "Clear dates",
                    onclick: move |_| onchange.call(Filter { since: None, until: None, ..filter }),
                }
            }
        }
    }
}

/// A button that shows `day` and opens the system's picker, which is an invisible field over it.
#[component]
fn Day(
    symbol: Symbol,
    label: &'static str,
    day: Option<Date>,
    onpick: EventHandler<Option<Date>>,
) -> Element {
    let words = use_words();
    let shown = day.map_or_else(|| words.tr(label).to_owned(), |day| day_text(day, words));
    let value = day.map(|day| day.to_string()).unwrap_or_default();
    rsx! {
        label { class: "stats-outlined stats-day",
            Icon { symbol, size: 18 }
            span { {shown} }
            input { r#type: "date", aria_label: words.tr(label), min: "{FIRST_DAY}", max: "{today()}", value,
                onchange: move |event| {
                    let text = event.value();
                    if !is_half_typed(&text) {
                        onpick.call(picked(&text, today()));
                    }
                },
            }
        }
    }
}
