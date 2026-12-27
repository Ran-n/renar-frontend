/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:42.132215
+ Revised: 	2026/12/27 16:14:53.206207
*/

//! The diary: everything the reader watched, the newest first, day by day.

mod days;
mod filter;
mod filters;
mod row;
mod source;

use dioxus::prelude::*;
use renar_ui_shared::{Screen, use_words};
use renar_ui_watch::{day_text, use_here};

use crate::fresh::use_fresh;
use crate::pieces::Page;
use crate::{Loaded, Scroll, Tail, use_list};
use days::openings;
pub(crate) use filter::Filter;
use filter::{restore, save};
use filters::{Days, Kinds};
pub(crate) use row::Row;
pub(crate) use source::Watches;

/// The diary's screen.
#[component]
pub fn DiaryScreen() -> Element {
    let words = use_words();
    let _here = use_here();
    let mut filter = use_signal(restore);
    let list = use_list(Watches(filter));
    use_fresh(Screen::Diary, move || list.refresh());
    let change = move |new: Filter| {
        if new != *filter.peek() {
            filter.set(new);
            save(&new);
            list.restart();
        }
    };
    rsx! {
        Page { title: words.tr("Diary"),
            Kinds { filter: filter(), onchange: change }
            Days { filter: filter(), onchange: change }
            Scroll { list,
                Loaded { list, empty: rsx! { Nothing { filtered: filter() != Filter::default() } },
                    Watched { list }
                    Tail { list, says_end: true }
                }
            }
        }
    }
}

#[component]
fn Nothing(filtered: bool) -> Element {
    let words = use_words();
    let text = if filtered {
        words.tr("Nothing watched matches these filters")
    } else {
        words.tr("Nothing watched yet")
    };
    rsx! { p { class: "stats-nothing", {text} } }
}

/// The rows, each day under its date.
#[component]
fn Watched(list: crate::List<Watches>) -> Element {
    let words = use_words();
    let rows = list.rows.read();
    let rows = rows.as_deref().unwrap_or_default();
    rsx! {
        for (index , (entry , opens)) in rows.iter().zip(openings(rows)).enumerate() {
            div { key: "{index}", class: "stats-day-row",
                if let Some(day) = opens {
                    h2 { {day_text(day, words)} }
                }
                Row { entry: entry.clone() }
            }
        }
    }
}
