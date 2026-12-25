/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.017979
+ Revised: 	2026/12/25 10:20:09.018575
*/

//! What others say of the book: its comments and its reviews, one at a time.

use dioxus::prelude::*;
use renar_platform_api::TitleRef;
use renar_platform_settings::Settings;
use renar_ui_shared::{Account, Icon, Symbol, use_words};
use renar_ui_talk::{Comments, Reviews};

const TABS: [(Symbol, &str); 2] = [(Symbol::Chat, "Comments"), (Symbol::Review, "Reviews")];

/// Where the open tab is kept, for every kind of title: each reader of a shared device has their own.
fn key(reader: Option<i64>) -> String {
    let tab = "renar.title.activity_tab";
    reader.map_or_else(|| tab.to_owned(), |reader| format!("{tab}.{reader}"))
}

fn saved(settings: &Settings, key: &str) -> usize {
    let tab = settings.get::<usize>(key);
    tab.filter(|&tab| tab < TABS.len()).unwrap_or(0)
}

/// The two tabs and the open one. The other stays built, with what was being written in it.
#[component]
pub fn Activity(title: TitleRef) -> Element {
    let words = use_words();
    let settings = use_context::<Settings>();
    let account = use_context::<Account>();
    let key = use_hook(|| key(account.now().map(|user| user.id)));
    let first = use_hook(|| saved(&settings, &key));
    let mut open = use_signal(|| first);
    let pick = use_callback(move |tab: usize| {
        open.set(tab);
        settings.set(&key, &tab);
    });
    let is_closed = move |tab: usize| open() != tab;
    rsx! {
        div { class: "tabs book-tabs", role: "tablist",
            for (at , (symbol , name)) in TABS.into_iter().enumerate() {
                button { key: "{at}", class: if open() == at { "on" }, r#type: "button", role: "tab",
                    aria_selected: open() == at, onclick: move |_| pick.call(at),
                    Icon { symbol }
                    span { {words.tr(name)} }
                }
            }
        }
        div { class: if is_closed(0) { "book-hidden" }, role: "tabpanel",
            Comments { title: title.clone() }
        }
        div { class: if is_closed(1) { "book-hidden" }, role: "tabpanel",
            Reviews { title }
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_platform_settings::Settings;

    use super::{key, saved};

    #[test]
    fn each_reader_keeps_their_own_tab_and_a_tab_there_isnt_is_the_first() {
        let settings = Settings::default();
        settings.set(&key(Some(1)), &1);
        settings.set(&key(Some(2)), &5);
        assert_eq!(saved(&settings, &key(Some(1))), 1);
        assert_eq!(saved(&settings, &key(Some(2))), 0);
        assert_eq!(saved(&settings, &key(None)), 0);
    }
}
