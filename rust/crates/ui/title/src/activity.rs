/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:48.833827
+ Revised: 	2026/12/25 10:20:10.736555
*/

//! What others say of the title: its comments and its reviews, one at a time.

use dioxus::prelude::*;
use renar_platform_settings::Settings;
use renar_ui_shared::{Account, Icon, Symbol, use_words};
use renar_ui_talk::{Comments, Reviews};

use crate::page::use_this_page;

const TABS: [(Symbol, &str); 2] = [(Symbol::Chat, "Comments"), (Symbol::Review, "Reviews")];

/// Where the open tab is kept: each reader of a shared device has their own.
fn key(reader: Option<i64>) -> String {
    let tab = "renar.title.activity_tab";
    reader.map_or_else(|| tab.to_owned(), |reader| format!("{tab}.{reader}"))
}

/// The two tabs and the open one. One that was open stays built, with what was being written in it.
#[component]
pub fn Activity() -> Element {
    let words = use_words();
    let page = use_this_page();
    let settings = use_context::<Settings>();
    let account = use_context::<Account>();
    let key = use_hook(|| key(account.now().map(|user| user.id)));
    let first = use_hook(|| {
        settings
            .get::<usize>(&key)
            .filter(|&tab| tab < TABS.len())
            .unwrap_or(0)
    });
    let mut open = use_signal(|| first);
    let mut seen = use_signal(|| [first == 0, first == 1]);
    let title = page.reference();
    let pick = use_callback(move |tab: usize| {
        open.set(tab);
        seen.write()[tab] = true;
        settings.set(&key, &tab);
    });
    rsx! {
        div { class: "tabs title-tabs", role: "tablist",
            for (at , (symbol , name)) in TABS.into_iter().enumerate() {
                button { key: "{at}", class: if open() == at { "on" }, r#type: "button", role: "tab",
                    aria_selected: open() == at, onclick: move |_| pick.call(at),
                    Icon { symbol }
                    span { {words.tr(name)} }
                }
            }
        }
        div { class: (open() != 0).then_some("title-hidden"), role: "tabpanel",
            if seen()[0] {
                Comments { title: title.clone(), episode: None }
            }
        }
        div { class: (open() != 1).then_some("title-hidden"), role: "tabpanel",
            if seen()[1] {
                Reviews { title }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::key;

    #[test]
    fn each_reader_keeps_their_own_tab() {
        assert_eq!(key(None), "renar.title.activity_tab");
        assert_eq!(key(Some(7)), "renar.title.activity_tab.7");
    }
}
