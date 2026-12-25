/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:34.503035
+ Revised: 	2026/12/25 02:50:34.503035
*/

//! Premium, other readers, and leaving.

use dioxus::prelude::*;
use renar_model_api::User;
use renar_ui_shared::{Nav, Screen, Symbol, use_words};

use crate::person::PREMIUM;
use crate::tiles::{Lead, Section, Tile};
use renar_ui_home::wording::dates::premium_end;

/// The rows of premium and of other readers.
#[component]
pub fn OtherTiles(user: User) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let until = user.premium_until.filter(|_| user.is_premium);
    let premium = until.map_or_else(
        || words.tr("Badge, colors and custom posters").to_owned(),
        |until| premium_end(until, words.lang()),
    );
    rsx! {
        Section { label: "Premium",
            Tile { lead: Lead::Art(PREMIUM, 24), title: words.tr("Premium"), about: premium,
                onclick: move |()| nav.go(Screen::Premium),
            }
        }
        Section { label: "Social",
            Tile { lead: Symbol::Feed, title: words.tr("Activity feed"), onclick: move |()| nav.go(Screen::Social) }
            Tile { lead: Symbol::Bell, title: words.tr("Notifications"),
                onclick: move |()| nav.go(Screen::Notifications),
            }
            Tile { lead: Symbol::PersonOff, title: words.tr("Blocked users"),
                onclick: move |()| nav.go(Screen::Blocked),
            }
        }
    }
}

/// The way out.
#[component]
pub fn SessionTile() -> Element {
    let words = use_words();
    rsx! {
        Section { label: "Session",
            Tile { lead: Symbol::SignOut, title: words.tr("Sign out"), chevron: false,
                onclick: move |()| renar_ui_auth::sign_out(),
            }
        }
    }
}
