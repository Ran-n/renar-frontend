/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:35.116953
+ Revised: 	2026/12/25 02:50:35.116953
*/

//! The button that follows someone, or stops following them.

use dioxus::prelude::*;
use renar_model_api::PublicUser;
use renar_platform_api::{Api, ApiError};
use renar_ui_shared::{IconButton, Symbol};
use renar_ui_stats::see_through;
use renar_ui_watch::complain;

/// Follows `user` or stops following them. `ondone` gets whether the reader follows them now; `ongone` is told when the
/// account was suspended, which is a plain failure without it.
#[component]
pub fn FollowButton(
    user: PublicUser,
    ondone: EventHandler<bool>,
    ongone: Option<EventHandler>,
) -> Element {
    let mut sending = use_signal(|| false);
    let (id, follows) = (user.id, user.is_following);
    let press = use_callback(move |_: MouseEvent| {
        if sending() {
            return;
        }
        sending.set(true);
        let api = consume_context::<Api>();
        spawn(async move {
            let answer = see_through(send(api, id, follows)).await;
            sending.set(false);
            match (answer, ongone) {
                (Ok(()), _) => ondone.call(!follows),
                (Err(ApiError::Refused { status: 410, .. }), Some(ongone)) => ongone.call(()),
                (Err(error), _) => complain(&error, None),
            }
        });
    });
    let onclick = (!sending()).then_some(press);
    rsx! {
        if follows {
            IconButton { symbol: Symbol::Check, label: "Unfollow", onclick }
        } else {
            IconButton { symbol: Symbol::AddOutline, label: "Follow", onclick }
        }
    }
}

/// Turns around whether the reader `follows` the person with this id.
async fn send(api: Api, id: i64, follows: bool) -> Result<(), ApiError> {
    if follows {
        api.unfollow(id).await
    } else {
        api.follow(id).await
    }
}
