/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:33.315515
+ Revised: 	2026/12/25 02:50:33.315515
*/

//! The profile's tab.

use dioxus::prelude::*;
use renar_model_api::User;
use renar_ui_security::DeletionPending;
use renar_ui_shared::{
    Account, Change, IconButton, Loading, Nav, Screen, Symbol, use_changes, use_words,
};
use renar_ui_stats::BadgeShelf;

use crate::numbers::{Numbers, NumbersRow, use_numbers};
use crate::opened::use_opened;
use crate::person::{Avatar, CrewLine, Face, Header, Username};
use crate::retry::Retry;
use crate::sections::{AboutTiles, AccountTiles, AppearanceTiles, OtherTiles, SessionTile};

/// The profile, without the tab bar under it.
#[component]
pub fn ProfileScreen() -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let account = use_context::<Account>();
    let numbers = use_numbers();
    use_opened(Screen::Profile, move || numbers.load());
    use_changes(move |change| {
        if change == Change::Everything {
            numbers.load();
        }
    });
    rsx! {
        header { class: "bar",
            IconButton { symbol: Symbol::Home, label: "Home", onclick: move |_| nav.go(Screen::Home) }
            h1 { {words.tr("Profile")} }
        }
        main { class: "page profile",
            match account.user() {
                Some(user) => rsx! { Whole { user, numbers } },
                None if (numbers.failed)() => rsx! {
                    Retry { text: words.tr("Could not load profile"), onretry: move |()| numbers.load() }
                },
                None => rsx! { Loading {} },
            }
        }
    }
}

#[component]
fn Whole(user: User, numbers: Numbers) -> Element {
    rsx! {
        Top { user: user.clone() }
        if user.deletion_requested_at.is_some() {
            DeletionPending {}
        }
        NumbersRow { numbers, user: user.clone() }
        BadgeShelf {}
        AccountTiles { user: user.clone() }
        OtherTiles { user: user.clone() }
        AppearanceTiles { user }
        SessionTile {}
        AboutTiles { server: numbers.server }
    }
}

#[component]
fn Top(user: User) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let face = Face::from(&user);
    let on_picture = face.background.is_some();
    rsx! {
        Header { face: face.clone(),
            button { r#type: "button", aria_label: words.tr("Edit profile"), onclick: move |_| nav.go(Screen::EditProfile),
                Avatar { face: face.clone(), radius: 44 }
            }
            Username { face: face.clone(), size: 22, on_picture }
            CrewLine { face }
            p { class: "dim", {user.email} }
        }
    }
}
