/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:35.396229
+ Revised: 	2026/12/28 07:30:15.845700
*/

//! The notifications: new episodes, badges and legal notices.

use dioxus::prelude::*;
use renar_model_api::Notification;
use renar_ui_shared::{Dialog, Icon, IconButton, Screen, Symbol, use_words};
use renar_ui_stats::{Loaded, Page, Scroll, Tail, use_fresh_list, use_list};
use renar_ui_watch::use_here;

use crate::board::{BADGE_EARNED, Board};
use crate::notice_text;
use crate::sources::Notices;

const LEGAL_UPDATE: &str = "legal_update";

fn symbol(kind: &str) -> Symbol {
    match kind {
        LEGAL_UPDATE => Symbol::Gavel,
        BADGE_EARNED => Symbol::MedalOutline,
        _ => Symbol::Tv,
    }
}

/// The reader's notifications.
#[component]
pub fn NotificationsScreen() -> Element {
    let _here = use_here();
    let words = use_words();
    let list = use_list(Notices);
    let board = use_hook(|| Board::new(list));
    let mut asking = board.asking;
    use_fresh_list(Screen::Notifications, list);
    let rows = list.rows.read().clone().unwrap_or_default();
    let actions = rsx! {
        IconButton { symbol: Symbol::CheckAll, label: "Mark all read", onclick: move |_| board.read_all() }
        IconButton { symbol: Symbol::DeleteSweep, label: "Delete all",
            disabled: (board.deleting)(), onclick: move |_| asking.set(true) }
    };
    rsx! {
        Page { title: words.tr("Notifications"), actions,
            Scroll { list,
                Loaded { list, empty: rsx! { Empty {} },
                    div { class: "social-cards",
                        for notice in rows {
                            Item { key: "{notice.id}", board, notice }
                        }
                    }
                    Tail { list }
                }
            }
            if asking() {
                DeleteAll { busy: (board.deleting)(), onclose: move |()| asking.set(false), onconfirm: move |()| board.delete(None) }
            }
        }
    }
}

#[component]
fn Empty() -> Element {
    let words = use_words();
    rsx! {
        div { class: "message social-empty",
            Icon { symbol: Symbol::BellOutline, size: 48 }
            p { {words.tr("No notifications yet.\nNew episodes of shows you track will show up here.")} }
        }
    }
}

/// One notification: a press goes to what it is about.
#[component]
fn Item(board: Board, notice: Notification) -> Element {
    let lang = use_words().lang();
    let (id, read) = (notice.id, notice.read);
    let title = notice_text::title(&notice, lang);
    let body = notice_text::body(&notice, lang);
    let icon = symbol(&notice.kind);
    let opening = use_memo(move || (board.opening)() == Some(id));
    let delete = use_callback(move |_: MouseEvent| board.delete(Some(id)));
    rsx! {
        div { class: if read { "social-notice" } else { "social-notice social-unread" },
            button { class: "social-press", r#type: "button", aria_busy: opening(),
                onclick: move |_| board.open(notice.clone()),
                Icon { symbol: if opening() { Symbol::Hourglass } else { icon } }
                span { class: "stats-grow",
                    b { {title.clone()} }
                    span { {body} }
                }
            }
            if !read {
                IconButton { symbol: Symbol::Tick, label: "Mark as read", of: title.clone(), onclick: move |_| board.read(id) }
            }
            IconButton { symbol: Symbol::Clear, label: "Delete", of: title,
                disabled: (board.deleting)(), onclick: delete,
            }
        }
    }
}

/// Asks before deleting them all. `onconfirm` runs after `onclose`, and outlives the question. It waits while another
/// is being deleted (`busy`).
#[component]
fn DeleteAll(busy: bool, onclose: EventHandler, onconfirm: EventHandler) -> Element {
    let words = use_words();
    rsx! {
        Dialog {
            title: words.tr("Delete all notifications?"), onclose,
            actions: rsx! {
                button { class: "text", r#type: "button", onclick: move |_| onclose.call(()), {words.tr("Cancel")} }
                button { class: "text social-danger", r#type: "button", disabled: busy,
                    onclick: move |_| {
                        onclose.call(());
                        onconfirm.call(());
                    },
                    {words.tr("Delete all")}
                }
            },
            p { {words.tr("This can't be undone.")} }
        }
    }
}
