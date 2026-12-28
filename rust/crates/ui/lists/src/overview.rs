/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:32.001144
+ Revised: 	2026/12/28 07:30:14.255446
*/

//! All the reader's lists: open, make, rename and delete them.

use dioxus::prelude::*;
use renar_model_api::TitleList;
use renar_model_i18n::fill;
use renar_platform_api::Api;
use renar_ui_shared::{
    Change, Dialog, Icon, IconButton, Loading, Nav, Screen, Symbol, Words, use_changes,
    use_is_open, use_return, use_words,
};

use crate::naming::NameDialog;
use crate::store::{Asking, Lists, use_lists};
use crate::{Failure, MenuItem, Tail, TailRow, is_near_the_end};

/// The reader's lists.
#[component]
pub fn ListsScreen() -> Element {
    let nav = use_context::<Nav>();
    let words = use_words();
    let lists = use_lists();
    // a list opened from here may have lost titles
    use_return(Screen::Lists, move || lists.load());
    let is_open = use_is_open(Screen::Lists);
    use_changes(move |change| {
        if change == Change::Everything && *is_open.peek() {
            lists.load();
        }
    });
    rsx! {
        div { class: "screen",
            header { class: "bar",
                IconButton { symbol: Symbol::Back, label: "Back", onclick: move |_| nav.back() }
                h1 { {words.tr("My Lists")} }
                IconButton { symbol: Symbol::Add, label: "New list", onclick: move |_| lists.ask(Asking::New) }
            }
            Rows { lists }
            Question { lists }
        }
    }
}

#[component]
fn Rows(lists: Lists) -> Element {
    let words = use_words();
    if *lists.failed.read() {
        return rsx! {
            div { class: "lists-page",
                Failure { text: words.tr("Could not load lists"), onretry: move |()| lists.retry() }
            }
        };
    }
    let rows = lists.rows.read();
    let Some(rows) = &*rows else {
        return rsx! { Loading {} };
    };
    let is_empty = rows.is_empty() && *lists.tail.read() == Tail::End;
    rsx! {
        div { class: "lists-page",
            onscroll: move |event| {
                if is_near_the_end(&event) {
                    lists.load_more();
                }
            },
            if is_empty {
                div { class: "lists-empty",
                    Icon { symbol: Symbol::ListPlay, size: 40 }
                    p { {words.tr("No lists yet")} }
                }
            }
            for list in rows.iter() {
                Row { key: "{list.id}", list: list.clone(), lists }
            }
            TailRow { tail: *lists.tail.read(), onretry: move |()| lists.load_more() }
        }
    }
}

#[component]
fn Row(list: TitleList, lists: Lists) -> Element {
    let nav = use_context::<Nav>();
    let words = use_words();
    let id = list.id;
    rsx! {
        div { class: "lists-row",
            button { class: "lists-open", r#type: "button", onclick: move |_| nav.go(Screen::List(id)),
                Icon { symbol: Symbol::ListPlay }
                span {
                    bdi { {list.name.clone()} }
                    small { {titles(list.item_count, words)} }
                }
            }
            IconButton {
                symbol: Symbol::More, label: "More options", of: list.name.clone(),
                onclick: move |_| lists.ask(Asking::Menu(list.clone())),
            }
        }
    }
}

/// How many titles a list has, in words.
fn titles(count: i32, words: Words) -> String {
    match count {
        1 => words.tr("1 title").to_owned(),
        count => fill(words.tr("{n} titles"), &[("n", &count.to_string())]),
    }
}

/// The question that is open, if any.
#[component]
fn Question(lists: Lists) -> Element {
    let close = move |()| lists.close();
    let busy = lists.saving.busy();
    match lists.asking.read().clone() {
        None => rsx! {},
        Some(Asking::Menu(list)) => rsx! { Menu { list, lists } },
        Some(Asking::Delete(list)) => rsx! { Delete { list, lists } },
        Some(Asking::New) => rsx! {
            NameDialog { label: "New list", busy, onclose: close,
                onsubmit: move |name: String| {
                    let api = consume_context::<Api>();
                    lists.save(async move { api.create_list(&name).await });
                },
            }
        },
        Some(Asking::Rename(list)) => rsx! {
            NameDialog { label: "Rename list", initial: list.name, busy, onclose: close,
                onsubmit: move |name: String| {
                    let api = consume_context::<Api>();
                    lists.save(async move { api.rename_list(list.id, &name).await });
                },
            }
        },
    }
}

#[component]
fn Menu(list: TitleList, lists: Lists) -> Element {
    let words = use_words();
    let renamed = list.clone();
    let title = list.name.clone();
    rsx! {
        Dialog {
            title, onclose: move |()| lists.close(),
            actions: rsx! {
                button { class: "text", r#type: "button", onclick: move |_| lists.close(), {words.tr("Close")} }
            },
            div { class: "options",
                MenuItem {
                    symbol: Symbol::Edit, text: words.tr("Rename"),
                    onpick: move |()| lists.ask(Asking::Rename(renamed.clone())),
                }
                MenuItem {
                    symbol: Symbol::Delete, text: words.tr("Delete"),
                    onpick: move |()| lists.ask(Asking::Delete(list.clone())),
                }
            }
        }
    }
}

/// Asks before a list is deleted. The question closes at once, so it is answered once.
#[component]
fn Delete(list: TitleList, lists: Lists) -> Element {
    let words = use_words();
    let warning = words.tr(r#"This removes "{name}" — the titles in it stay in your library."#);
    let id = list.id;
    rsx! {
        Dialog {
            title: words.tr("Delete list?"), onclose: move |()| lists.close(),
            actions: rsx! {
                button { class: "text", r#type: "button", onclick: move |_| lists.close(), {words.tr("Cancel")} }
                button { class: "text lists-danger", r#type: "button",
                    onclick: move |_| {
                        let api = consume_context::<Api>();
                        lists.close();
                        lists.delete(async move { api.delete_list(id).await });
                    },
                    {words.tr("Delete")}
                }
            },
            p { {fill(warning, &[("name", &list.name)])} }
        }
    }
}
