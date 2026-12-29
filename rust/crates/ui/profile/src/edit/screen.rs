/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:32.673174
+ Revised: 	2026/12/29 10:17:06.555577
*/

//! The screen itself.

use dioxus::prelude::*;
use renar_platform_api::ApiError;
use renar_ui_auth::ended;
use renar_ui_security::DeleteAccount;
use renar_ui_shared::{Account, Icon, IconButton, Loading, Nav, Submit, Symbol, use_words};

use super::avatar::ChangeAvatar;
use super::fields::{FieldRow, Fields, use_fields};
use super::pending::Pending;
use super::proof::AskPassword;
use super::row::Which;
use crate::account::refresh;
use crate::retry::Retry;

/// Changes who the reader is: picture, name and address. Deleting the account starts here too.
#[component]
pub fn EditProfileScreen() -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let account = use_context::<Account>();
    let fields = use_fields();
    let mut shown = use_signal(|| account.now());
    // also while the code's screen covers this one, or the address before would be there to save again
    use_effect(move || {
        let user = account.user();
        if *shown.peek() != user {
            fields.follow(shown.peek().as_ref());
            shown.set(user);
        }
    });
    let mut problem = use_signal(|| None::<ApiError>);
    let mut loading = use_future(move || async move {
        problem.set(None);
        match refresh().await {
            Ok(()) => {}
            Err(error) if ended(&error) => {}
            Err(error) => problem.set(Some(error)),
        }
    });
    let body = match (account.user(), &*problem.read()) {
        (Some(user), _) => rsx! {
            ChangeAvatar { user: user.clone() }
            Form { fields }
            Pending { user, fields }
            Leave {}
        },
        (None, Some(error)) => rsx! {
            Retry { text: words.error(error), onretry: move |()| loading.restart() }
        },
        (None, None) => rsx! { Loading {} },
    };
    rsx! {
        div { class: "screen",
            header { class: "bar",
                IconButton { symbol: Symbol::Back, label: "Back", onclick: move |_| nav.back() }
                h1 { {words.tr("Edit profile")} }
            }
            main { class: "page profile-edit", {body} }
        }
    }
}

#[component]
fn Form(fields: Fields) -> Element {
    let words = use_words();
    rsx! {
        form { novalidate: true,
            onsubmit: move |event| {
                event.prevent_default();
                fields.save_all();
            },
            FieldRow { fields, which: Which::Name }
            FieldRow { fields, which: Which::Email }
            Submit { symbol: Symbol::Tick, label: words.tr("Save changes"), busy: (fields.busy)() }
        }
        if let Some(change) = (fields.unproven)() {
            AskPassword { fields, change }
        }
    }
}

/// The way to delete the account, away from the rest.
#[component]
fn Leave() -> Element {
    let words = use_words();
    let mut open = use_signal(|| false);
    rsx! {
        hr {}
        button { class: "profile-delete", r#type: "button", onclick: move |_| open.set(true),
            Icon { symbol: Symbol::Delete }
            {words.tr("Delete account…")}
        }
        if open() {
            DeleteAccount { onclose: move |()| open.set(false) }
        }
    }
}
