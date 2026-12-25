/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:35.485646
+ Revised: 	2026/12/25 10:20:10.112932
*/

//! One person in a list of people.

use dioxus::prelude::*;
use renar_model_api::PublicUser;
use renar_ui_profile::{Avatar, Username};
use renar_ui_shared::{Nav, use_words};

use crate::Social;
use crate::face::face_of;
use crate::follow::{FollowButton, Follows};
use crate::wording::row_counts;

/// Someone, their numbers, and the button to follow them; a press opens their profile. `ondone` is told when the reader
/// followed them, or stopped.
#[component]
pub fn PersonRow(user: PublicUser, ondone: EventHandler<Follows>) -> Element {
    let nav = use_context::<Nav>();
    let social = use_context::<Social>();
    let counts = row_counts(&user, use_words().lang());
    let face = face_of(&user);
    let (id, name) = (user.id, user.username.clone());
    rsx! {
        div { class: "social-row",
            button { class: "social-press", r#type: "button",
                onclick: move |_| nav.go(social.page_of(id, &name)),
                Avatar { face: face.clone(), radius: 20 }
                span { class: "stats-grow",
                    Username { face, size: 14 }
                    small { {counts} }
                }
            }
            FollowButton { user, ondone }
        }
    }
}
