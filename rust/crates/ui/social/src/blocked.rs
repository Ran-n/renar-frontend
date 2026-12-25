/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:34.908486
+ Revised: 	2026/12/25 02:50:34.908486
*/

//! The people the reader blocked.

use dioxus::prelude::*;
use renar_model_api::PublicUser;
use renar_model_i18n::fill;
use renar_platform_api::Api;
use renar_ui_profile::{Avatar, Username};
use renar_ui_shared::{Change, Changes, Screen, Toasts, use_words};
use renar_ui_stats::{List, Loaded, Page, Scroll, Tail, see_through, use_fresh, use_list};
use renar_ui_watch::{complain, use_here};

use crate::face::face_of;
use crate::sources::Blocked;

/// Everyone the reader blocked, and the way to unblock each.
#[component]
pub fn BlockedScreen() -> Element {
    let _here = use_here();
    let words = use_words();
    let list = use_list(Blocked);
    use_fresh(Screen::Blocked, move || list.refresh());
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

#[component]
fn Row(list: List<Blocked>, user: PublicUser) -> Element {
    let words = use_words();
    let mut sending = use_signal(|| false);
    let face = face_of(&user);
    let id = user.id;
    let done = fill(
        words.tr("{username} unblocked"),
        &[("username", &user.username)],
    );
    let unblock = move |_| {
        sending.set(true);
        let (api, done) = (consume_context::<Api>(), done.clone());
        spawn(async move {
            let answer = see_through(async move { api.unblock(id).await }).await;
            sending.set(false);
            match answer {
                Ok(()) => {
                    consume_context::<Toasts>().say(done);
                    // what they wrote can be seen again
                    consume_context::<Changes>().note(Change::Everything);
                    list.remove(id);
                }
                Err(error) => complain(&error, None),
            }
        });
    };
    rsx! {
        div { class: "social-row",
            Avatar { face: face.clone(), radius: 18 }
            span { class: "stats-grow", Username { face, size: 14 } }
            button { class: "stats-outlined", r#type: "button", disabled: sending(), onclick: unblock,
                {words.tr("Unblock")}
            }
        }
    }
}
