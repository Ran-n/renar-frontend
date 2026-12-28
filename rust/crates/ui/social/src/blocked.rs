/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:34.908486
+ Revised: 	2026/12/28 07:30:15.534771
*/

//! The people the reader blocked.

use dioxus::prelude::*;
use renar_model_api::PublicUser;
use renar_model_i18n::fill;
use renar_platform_api::Api;
use renar_ui_profile::{Avatar, Username};
use renar_ui_shared::{Change, Changes, Screen, Toasts, outlive, said_of, use_words};
use renar_ui_stats::{List, Loaded, Page, Scroll, Tail, use_fresh_list, use_list};
use renar_ui_watch::{complain, use_here};

use crate::face::face_of;
use crate::sources::Blocked;

/// Everyone the reader blocked, and the way to unblock each.
#[component]
pub fn BlockedScreen() -> Element {
    let _here = use_here();
    let words = use_words();
    let list = use_list(Blocked);
    use_fresh_list(Screen::Blocked, list);
    let rows = list.rows.read().clone().unwrap_or_default();
    let empty = rsx! { p { class: "dim", {words.tr("You haven't blocked anyone")} } };
    rsx! {
        Page { title: words.tr("Blocked users"),
            Scroll { list,
                Loaded { list, empty,
                    div {
                        for user in rows {
                            Row { key: "{user.id}", list, user }
                        }
                    }
                    Tail { list }
                }
            }
        }
    }
}

/// Unblocks the person `id` and tells the reader and the other screens, whatever screen is open by then. Whether it
/// was done.
async fn unblocked(id: i64, done: String) -> bool {
    match consume_context::<Api>().unblock(id).await {
        Ok(()) => {
            consume_context::<Toasts>().say(done);
            // what they wrote can be seen again
            consume_context::<Changes>().note(Change::Everything);
            true
        }
        Err(error) => {
            complain(&error, None);
            false
        }
    }
}

#[component]
fn Row(list: List<Blocked>, user: PublicUser) -> Element {
    let words = use_words();
    let mut sending = use_signal(|| false);
    let face = face_of(&user);
    let id = user.id;
    let named = said_of(words.tr("Unblock"), &user.username);
    let done = fill(
        words.tr("{username} unblocked"),
        &[("username", &user.username)],
    );
    let unblock = move |_| {
        sending.set(true);
        let unblocked = outlive(unblocked(id, done.clone()));
        spawn(async move {
            let unblocked = unblocked.await;
            sending.set(false);
            if unblocked == Some(true) {
                list.remove(id);
            }
        });
    };
    rsx! {
        div { class: "social-row",
            Avatar { face: face.clone(), radius: 18 }
            span { class: "stats-grow", Username { face, size: 14 } }
            button { class: "stats-outlined", r#type: "button", aria_label: named, disabled: sending(), onclick: unblock,
                {words.tr("Unblock")}
            }
        }
    }
}
