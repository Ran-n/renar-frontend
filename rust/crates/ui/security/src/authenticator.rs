/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:10.209771
+ Revised: 	2026/12/25 03:01:19.667330
*/

//! The account's authenticator: off, turning it on runs the set-up in place; on, it says how many recovery codes are
//! left and offers new ones and turning it off, each for a current code. An account with a role has to keep it.

mod asking;

use dioxus::prelude::*;
use renar_model_api::{AuthenticatorStatus, User};
use renar_model_i18n::{Lang, fill};
use renar_platform_api::{Api, ApiError};
use renar_ui_auth::{RecoveryCodes, SetUp, ended, fresh};
use renar_ui_shared::{Account, Icon, IconButton, Loading, Nav, Problem, Symbol, Words, use_words};

use crate::sending::send;
use asking::{AskCode, Wish};

#[derive(Clone, PartialEq)]
enum Shows {
    Loading,
    Failed(String),
    Status(AuthenticatorStatus),
    SetUp,
    AskCode(Wish),
}

#[derive(Clone, Copy, PartialEq)]
struct Security {
    shows: Signal<Shows>,
    /// Counts the times the status was asked for.
    round: Signal<u32>,
    words: Words,
}

impl Security {
    async fn load(mut self) {
        self.shows.set(Shows::Loading);
        match consume_context::<Api>().authenticator().await {
            Ok(status) => {
                note(|user| user.authenticator_enabled = status.enabled);
                self.shows.set(Shows::Status(status));
            }
            Err(error) if ended(&error) => {}
            Err(error) => self.shows.set(Shows::Failed(self.words.error(&error))),
        }
    }

    /// Reads the status again. The screen does it, as the part that asks is gone once the status loads.
    fn reload(mut self) {
        *self.round.write() += 1;
    }

    fn open(mut self, shows: Shows) {
        self.shows.set(shows);
    }
}

/// Does what `code` was asked for, also when the screen is left meanwhile.
fn grant(wish: Wish, code: String) -> impl Future<Output = Option<Result<(), ApiError>>> {
    let (api, fresh) = (consume_context::<Api>(), fresh());
    let work = async move {
        match wish {
            Wish::NewCodes => fresh.show(api.new_recovery_codes(&code).await?),
            Wish::TurnOff => {
                api.disable_authenticator(&code).await?;
                note(|user| user.authenticator_enabled = false);
            }
        }
        Ok(())
    };
    send(work, ended)
}

/// Tells the rest of the app whether the account has an authenticator: changing the password asks for its code then.
fn note(change: impl FnOnce(&mut User)) {
    let account = consume_context::<Account>();
    if let Some(mut user) = account.now() {
        change(&mut user);
        account.set(Some(user));
    }
}

/// How many recovery codes are left, in words.
fn left(codes: i32, lang: Lang) -> String {
    if codes == 1 {
        return lang.tr("1 recovery code left").to_owned();
    }
    fill(
        lang.tr("{n} recovery codes left"),
        &[("n", &codes.to_string())],
    )
}

/// The security screen.
#[component]
pub fn SecurityScreen() -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let security = Security {
        shows: use_signal(|| Shows::Loading),
        round: use_signal(|| 0),
        words,
    };
    use_effect(move || {
        (security.round)();
        spawn(security.load());
    });
    let fresh = use_hook(fresh);
    let codes = fresh.codes();
    let shows = security.shows.read().clone();
    rsx! {
        div { class: "screen",
            header { class: "bar",
                IconButton { symbol: Symbol::Back, label: "Back", onclick: move |_| nav.back() }
                h1 { {words.tr("Security")} }
            }
            main { class: "page security-page",
                if let Some(codes) = codes {
                    RecoveryCodes { codes,
                        onsaved: move |()| {
                            fresh.forget();
                            security.reload();
                        },
                    }
                } else {
                    Now { security, shows }
                }
            }
        }
    }
}

/// The status, or what was opened from it.
#[component]
fn Now(security: Security, shows: Shows) -> Element {
    let words = use_words();
    match shows {
        Shows::Loading => rsx! { Loading {} },
        Shows::Failed(why) => rsx! {
            Problem { text: why }
            button { class: "security-outlined", r#type: "button", onclick: move |_| security.reload(),
                Icon { symbol: Symbol::Refresh, size: 18 }
                span { {words.tr("Try again")} }
            }
        },
        Shows::Status(status) if status.enabled => rsx! { On { security, status } },
        Shows::Status(_) => rsx! { Off { security } },
        Shows::SetUp => rsx! { SetUp { onsaved: move |()| security.reload() } },
        Shows::AskCode(wish) => rsx! { AskCode { security, wish } },
    }
}

#[component]
fn Off(security: Security) -> Element {
    let words = use_words();
    rsx! {
        h2 { {words.tr("Authenticator: off")} }
        p { {words.tr("Turn it on and signing in asks for a code from your authenticator app after the password.")} }
        button { class: "security-filled", r#type: "button", onclick: move |_| security.open(Shows::SetUp),
            Icon { symbol: Symbol::Shield, size: 18 }
            span { {words.tr("Turn on")} }
        }
    }
}

#[component]
fn On(security: Security, status: AuthenticatorStatus) -> Element {
    let words = use_words();
    rsx! {
        h2 { {words.tr("Authenticator: on")} }
        p { {left(status.recovery_codes_left, words.lang())} }
        button { class: "security-outlined", r#type: "button",
            onclick: move |_| security.open(Shows::AskCode(Wish::NewCodes)),
            {words.tr("New recovery codes")}
        }
        if status.required {
            p { em { {words.tr("Your account needs it, so it can't be turned off.")} } }
        } else {
            button { class: "text", r#type: "button", onclick: move |_| security.open(Shows::AskCode(Wish::TurnOff)),
                {words.tr("Turn off")}
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_model_i18n::Lang;

    use super::left;

    #[test]
    fn one_code_left_is_said_in_the_singular() {
        let said = [0, 1, 2].map(|codes| left(codes, Lang::English));
        assert_eq!(
            said,
            [
                "0 recovery codes left",
                "1 recovery code left",
                "2 recovery codes left"
            ]
        );
    }
}
