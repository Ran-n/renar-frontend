/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:34.417457
+ Revised: 	2026/12/29 16:29:19.830421
*/

//! What the account is and holds.

use dioxus::prelude::*;
use renar_model_api::User;
use renar_ui_auth::confirming;
use renar_ui_security::ChangePassword;
use renar_ui_shared::{Nav, Screen, Symbol, Why, use_words};

use crate::switches::{AccountSwitch, Choice};
use crate::tiles::{Section, Tile};

/// The account's rows.
#[component]
pub fn AccountTiles(user: User) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let offered = user.email_confirmation_bypassed.then(|| user.clone());
    rsx! {
        Section { label: "Account",
            Tile { lead: Symbol::Person, title: words.tr("Edit profile"), about: words.tr("Name, email and photo"),
                onclick: move |()| nav.go(Screen::EditProfile),
            }
            Password {}
            Tile { lead: Symbol::Shield, title: words.tr("Security"),
                about: words.tr("Ask for a code from an authenticator app when signing in"),
                onclick: move |()| nav.go(Screen::Security),
            }
            Tile { lead: Symbol::ListPlay, title: words.tr("My Lists"),
                about: words.tr("Your custom collections of titles"), onclick: move |()| nav.go(Screen::Lists),
            }
            if let Some(user) = offered {
                Tile { lead: Symbol::Read, title: words.tr("Verify email"),
                    about: words.tr("Optional, with no obligation to confirm"),
                    onclick: move |()| nav.go(Screen::ConfirmEmail(Box::new(confirming(&user, Why::Offered)))),
                }
            }
            Tile { lead: Symbol::Download, title: words.tr("Export your data"),
                about: words.tr("Download everything Renar stores about your account"),
                onclick: move |()| nav.go(Screen::Export),
            }
            Tile { lead: Symbol::Inbox, title: words.tr("Import"),
                about: words.tr("Restore a Renar export, or migrate from TV Time"),
                onclick: move |()| nav.go(Screen::Import),
            }
            AccountSwitch { choice: Choice::OpenOnHome, user: user.clone() }
            // a server from before it doesn't say
            if user.shows_leaks.is_some() {
                AccountSwitch { choice: Choice::Leaks, user }
            }
        }
    }
}

#[component]
fn Password() -> Element {
    let words = use_words();
    let mut open = use_signal(|| false);
    rsx! {
        Tile { lead: Symbol::Lock, title: words.tr("Change password"), onclick: move |()| open.set(true) }
        if open() {
            ChangePassword { onclose: move |()| open.set(false) }
        }
    }
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_model_api::User;
    use renar_ui_shared::testing::{told, use_app};

    use super::AccountTiles;

    #[component]
    fn App(user: User) -> Element {
        use_app();
        rsx! {
            AccountTiles { user }
        }
    }

    /// Whether each switch is on, for an account that the server says this of.
    fn switches(shows_leaks: Option<bool>) -> Vec<String> {
        let user = User {
            home_on_launch: true,
            shows_leaks,
            ..User::default()
        };
        let drawn = VirtualDom::new_with_props(App, AppProps { user }).rebuild_to_vec();
        told(&drawn, "aria-checked")
    }

    #[test]
    fn leaks_have_a_switch_only_where_the_server_knows_of_them() {
        assert_eq!(switches(Some(false)), ["true", "false"]);
        assert_eq!(switches(Some(true)), ["true", "true"]);
        assert_eq!(switches(None), ["true"]);
    }
}
