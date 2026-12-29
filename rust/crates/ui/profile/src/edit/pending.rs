/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:32.560044
+ Revised: 	2026/12/29 09:25:36.770669
*/

//! An address that waits for its code.

use dioxus::prelude::*;
use renar_model_api::User;
use renar_model_i18n::fill;
use renar_ui_auth::confirming;
use renar_ui_shared::{Nav, Screen, Why, use_words};

use super::fields::Fields;

/// The address asked for, with the way to its code and the way back.
#[component]
pub fn Pending(user: User, fields: Fields) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let Some(email) = user.pending_email.clone() else {
        return rsx! {};
    };
    let line = words.tr("Your email changes to {email} once you enter the code we sent there.");
    rsx! {
        div { class: "profile-pending",
            p { class: "dim", {fill(line, &[("email", &email)])} }
            button { class: "text", r#type: "button",
                onclick: move |_| nav.go(Screen::ConfirmEmail(Box::new(confirming(&user, Why::Reminded)))),
                {words.tr("Enter the code")}
            }
            button { class: "text", r#type: "button", disabled: (fields.busy)(), onclick: move |_| fields.cancel_change(),
                {words.tr("Cancel the change")}
            }
        }
    }
}
