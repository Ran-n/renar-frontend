/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:08.838162
+ Revised: 	2026/12/29 20:30:01.767515
*/

//! The notice on Home and the tabs, above the tab bar, for an account whose address isn't confirmed. It is part of the
//! page, so it covers nothing, and stays until the address is confirmed or the reader puts it away.

use std::time::Duration;

use dioxus::prelude::*;
use renar_model_api::User;
use renar_ui_shared::{
    Account, Card, Confirming, Icon, IconButton, Nav, Screen, Symbol, Tone, Why, use_words,
};

/// How long it fades, as in the stylesheet.
const FADES: Duration = Duration::from_millis(180);

/// What the confirmation screen needs for the signed-in `user`. A change of address that waits is always what it is
/// about, whatever `why` says.
#[must_use]
pub fn confirming(user: &User, why: Why) -> Confirming {
    Confirming {
        why: if user.pending_email.is_some() {
            Why::Reminded
        } else {
            why
        },
        username: user.username.clone(),
        password: None,
        email: user.email.clone(),
        pending: user.pending_email.clone(),
        days_left: user.grace_days_remaining,
    }
}

/// The notice, while it is needed; a press on it opens the confirmation screen.
#[component]
pub fn ConfirmReminder() -> Element {
    let account = use_context::<Account>();
    rsx! {
        if account.needs_reminding() {
            Notice {}
        }
    }
}

#[component]
fn Notice() -> Element {
    let words = use_words();
    let (account, nav) = (use_context::<Account>(), use_context::<Nav>());
    let mut leaving = use_signal(|| false);
    let open = move |_: MouseEvent| {
        if let Some(user) = account.now() {
            nav.go(Screen::ConfirmEmail(Box::new(confirming(
                &user,
                Why::Reminded,
            ))));
        }
    };
    let dismiss = move |_: MouseEvent| {
        leaving.set(true);
        spawn(async move {
            renar_platform_time::sleep(FADES).await;
            account.dismiss_reminder();
        });
    };
    rsx! {
        div { class: if leaving() { "auth-reminder leaving" } else { "auth-reminder" },
            Card { symbol: Symbol::Unread, tone: Tone::Reminder,
                button { class: "auth-reminder-open", r#type: "button", onclick: open,
                    span { {words.tr("Confirm your email address")} }
                    span { class: "auth-reminder-go", Icon { symbol: Symbol::Chevron, size: 16 } }
                }
                IconButton { symbol: Symbol::Clear, label: "Dismiss", onclick: dismiss }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::User;
    use renar_ui_shared::Why;

    use super::confirming;

    #[test]
    fn a_change_that_waits_is_a_reminder_and_never_an_offer() {
        let mut user = User {
            username: "reader".into(),
            email: "old@example.org".into(),
            grace_days_remaining: Some(4),
            ..User::default()
        };
        let who = confirming(&user, Why::Offered);
        assert_eq!(
            (who.why, who.days_left, who.password),
            (Why::Offered, Some(4), None)
        );
        user.pending_email = Some("new@example.org".into());
        let who = confirming(&user, Why::Offered);
        assert_eq!(
            (who.why, who.pending.as_deref()),
            (Why::Reminded, Some("new@example.org"))
        );
    }
}
