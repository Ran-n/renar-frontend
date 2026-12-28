/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:35.116953
+ Revised: 	2026/12/28 07:30:15.715329
*/

//! The button that follows someone, or stops following them.

use dioxus::prelude::*;
use renar_model_api::PublicUser;
use renar_platform_api::{Api, ApiError};
use renar_ui_shared::{IconButton, Symbol};
use renar_ui_stats::see_through;
use renar_ui_watch::complain;

/// Whether the reader follows someone.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Follows {
    /// They do.
    Yes,
    /// They don't.
    No,
}

impl Follows {
    /// The other one: what a press on the button leads to.
    const fn turned(self) -> Self {
        match self {
            Self::Yes => Self::No,
            Self::No => Self::Yes,
        }
    }
}

impl From<bool> for Follows {
    fn from(follows: bool) -> Self {
        if follows { Self::Yes } else { Self::No }
    }
}

impl From<Follows> for bool {
    fn from(follows: Follows) -> Self {
        follows == Follows::Yes
    }
}

/// Follows `user` or stops following them. `ondone` gets whether the reader follows them now; `ongone` is told when the
/// account was suspended, which is a plain failure without it.
#[component]
pub fn FollowButton(
    user: PublicUser,
    ondone: EventHandler<Follows>,
    ongone: Option<EventHandler>,
) -> Element {
    let mut sending = use_signal(|| false);
    let (id, follows, name) = (user.id, user.is_following, user.username);
    let press = use_callback(move |_: MouseEvent| {
        if sending() {
            return;
        }
        sending.set(true);
        let api = consume_context::<Api>();
        spawn(async move {
            let answer = see_through(send(api, id, follows.into())).await;
            sending.set(false);
            match (answer, ongone) {
                (Ok(()), _) => ondone.call(Follows::from(follows).turned()),
                (Err(ApiError::Refused { status: 410, .. }), Some(ongone)) => ongone.call(()),
                (Err(error), _) => complain(&error, None),
            }
        });
    });
    rsx! {
        if follows {
            IconButton { symbol: Symbol::Check, label: "Unfollow", of: name, disabled: sending(), onclick: press }
        } else {
            IconButton { symbol: Symbol::AddOutline, label: "Follow", of: name, disabled: sending(), onclick: press }
        }
    }
}

/// Turns around whether the reader `follows` the person with this id.
async fn send(api: Api, id: i64, follows: Follows) -> Result<(), ApiError> {
    match follows {
        Follows::Yes => api.unfollow(id).await,
        Follows::No => api.follow(id).await,
    }
}
