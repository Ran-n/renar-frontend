/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:30.812835
+ Revised: 	2026/12/25 02:50:30.812835
*/

//! What can be done to a title from the shelf, and the question before it is removed.

use dioxus::prelude::*;
use renar_model_api::Entry;
use renar_model_i18n::fill;
use renar_platform_api::TitleRef;
use renar_ui_lists::{AddToList, MenuItem};
use renar_ui_shared::{Dialog, Icon, IconButton, Symbol, Toasts, use_words};

use crate::label::status_name;
use crate::manner::use_manner;
use crate::rows::Row;
use crate::rules::{has_a_next_episode, has_notes, is_web_link, next_statuses};
use crate::store::Asking;
use crate::{Beyond, Library};

/// The question that is open over the shelf, if any.
#[component]
pub fn Question() -> Element {
    let mut library = use_context::<Library>();
    let manner = use_manner();
    let asking = library.asking.read().clone();
    match asking {
        None => rsx! {},
        Some(Asking::Menu(row)) => rsx! { Menu { row } },
        Some(Asking::Remove(row)) => rsx! { Remove { row } },
        Some(Asking::List(row)) => {
            let title = TitleRef {
                kind: row.media_type,
                id: row.title_id,
                name: manner.read().name(&row),
            };
            rsx! { AddToList { title, onclose: move |()| library.asking.set(None) } }
        }
    }
}

#[component]
fn Menu(row: Row) -> Element {
    let mut library = use_context::<Library>();
    let words = use_words();
    let title = use_manner().read().name(&row);
    let mut close = move || library.asking.set(None);
    rsx! {
        Dialog {
            title, onclose: move |()| close(),
            actions: rsx! {
                button { class: "text", r#type: "button", onclick: move |_| close(), {words.tr("Close")} }
            },
            div { class: "options",
                Marks { row: row.clone() }
                if let Some(url) = row.url.clone().filter(|url| !url.is_empty()) {
                    Link { url }
                }
                Rest { row }
            }
        }
    }
}

/// What changes the entry: favourite, the statuses it can go to, its next episode.
#[component]
fn Marks(row: Row) -> Element {
    let mut library = use_context::<Library>();
    let words = use_words();
    let mark = |status| {
        let name = words.tr(status_name(status, row.media_type));
        fill(words.tr("Mark as {status}"), &[("status", name)])
    };
    let (symbol, text) = if row.is_favorite {
        (Symbol::HeartBroken, words.tr("Unfavorite"))
    } else {
        (Symbol::Heart, words.tr("Favorite"))
    };
    let (liked, next) = (row.clone(), row.clone());
    let statuses = next_statuses(&row).into_iter();
    let statuses = statuses.map(|status| (status, mark(status), row.clone()));
    rsx! {
        MenuItem {
            symbol, text,
            onpick: move |()| {
                library.asking.set(None);
                library.toggle_favorite(&liked);
            },
        }
        for (status , text , row) in statuses {
            MenuItem { key: "{status.wire()}", symbol: Symbol::Next, text,
                onpick: move |()| {
                    library.asking.set(None);
                    library.set_status(&row, status);
                },
            }
        }
        if has_a_next_episode(&next) {
            MenuItem { symbol: Symbol::PlusOne, text: words.tr("Watched next episode"),
                onpick: move |()| {
                    library.asking.set(None);
                    library.watch_next(&next);
                },
            }
        }
    }
}

/// The reader's own link for the title. The page hands a web address to the system's browser; any other is refused.
#[component]
fn Link(url: String) -> Element {
    let mut library = use_context::<Library>();
    let toasts = use_context::<Toasts>();
    let words = use_words();
    let text = words.tr("Open link");
    if is_web_link(&url) {
        return rsx! {
            a { class: "library-link", href: url, onclick: move |_| library.asking.set(None),
                Icon { symbol: Symbol::OpenOutside }
                span { {text} }
            }
        };
    }
    rsx! {
        MenuItem { symbol: Symbol::OpenOutside, text,
            onpick: move |()| {
                tracing::warn!("refused to open a link that isn't a web address");
                library.asking.set(None);
                toasts.complain(words.tr("Something went wrong"));
            },
        }
    }
}

/// Lists, sharing and removing.
#[component]
fn Rest(row: Row) -> Element {
    let mut library = use_context::<Library>();
    let beyond = use_context::<Beyond>();
    let words = use_words();
    let (listed, shared) = (row.clone(), row.clone());
    rsx! {
        MenuItem { symbol: Symbol::ListAdd, text: words.tr("Add to list…"),
            onpick: move |()| library.asking.set(Some(Asking::List(listed.clone()))),
        }
        if let Some(share) = beyond.onshare {
            MenuItem { symbol: Symbol::Share, text: words.tr("Share"),
                onpick: move |()| {
                    library.asking.set(None);
                    share.call(Entry::clone(&shared));
                },
            }
        }
        MenuItem { symbol: Symbol::Delete, text: words.tr("Remove"),
            onpick: move |()| library.asking.set(Some(Asking::Remove(row.clone()))),
        }
    }
}

/// Asks before a title is removed. The question closes at once, so it is answered once.
#[component]
fn Remove(row: Row) -> Element {
    let mut library = use_context::<Library>();
    let words = use_words();
    let name = use_manner().read().name(&row);
    let title = fill(words.tr(r#"Remove "{title}"?"#), &[("title", &name)]);
    let id = row.id;
    rsx! {
        Dialog {
            title, onclose: move |()| library.asking.set(None),
            actions: rsx! {
                IconButton { symbol: Symbol::Clear, label: "Cancel", onclick: move |_| library.asking.set(None) }
                span { class: "library-danger",
                    IconButton { symbol: Symbol::DeleteForever, label: "Remove",
                        onclick: move |_| {
                            library.asking.set(None);
                            library.remove(id);
                        },
                    }
                }
            },
            if has_notes(&row) {
                p { class: "library-danger",
                    {words.tr("This will also erase its logged progress and rating — this can't be undone.")}
                }
            }
        }
    }
}
