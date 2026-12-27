/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:10.678933
+ Revised: 	2026/12/27 23:47:02.539381
*/

//! The notice on the profile of an account that waits to be deleted, with the way to keep it.

use dioxus::prelude::*;
use renar_model_i18n::{Lang, fill};
use renar_platform_api::Api;
use renar_ui_auth::{ended, refresh, save};
use renar_ui_shared::{Account, Card, Symbol, Toasts, Tone, use_words};

/// When the deletion takes effect, in words; the server doesn't always say how many `days` are left.
fn when(days: Option<i32>, lang: Lang) -> String {
    match days {
        Some(1) => lang
            .tr("This account will be permanently deleted in 1 day.")
            .to_owned(),
        Some(days) if days > 1 => {
            let line = lang.tr("This account will be permanently deleted in {days} days.");
            fill(line, &[("days", &days.to_string())])
        }
        _ => lang
            .tr("This account is scheduled for permanent deletion.")
            .to_owned(),
    }
}

/// The notice, for as long as the signed-in account waits to be deleted.
#[component]
pub fn DeletionPending() -> Element {
    let account = use_context::<Account>();
    let user = account
        .user()
        .filter(|user| user.deletion_requested_at.is_some());
    rsx! {
        if let Some(user) = user {
            Pending { days: user.deletion_grace_days_remaining }
        }
    }
}

#[component]
fn Pending(days: Option<i32>) -> Element {
    let words = use_words();
    let mut busy = use_signal(|| false);
    use_future(move || async move {
        if days.is_none() {
            learn_days().await;
        }
    });
    let cancel = move |_: MouseEvent| {
        if *busy.peek() {
            return;
        }
        busy.set(true);
        let cancelling = save(|api| async move { api.cancel_deletion().await });
        spawn(async move {
            let done = cancelling.await;
            busy.set(false);
            match done {
                Ok(_) => {}
                Err(error) if ended(&error) => {}
                Err(error) => consume_context::<Toasts>().complain(words.error(&error)),
            }
        });
    };
    rsx! {
        div { class: "security-pending",
            Card { symbol: Symbol::Warning, tone: Tone::Danger,
                div { class: "security-pending-text",
                    strong { {words.tr("Account deletion pending")} }
                    small { {when(days, words.lang())} }
                }
                button { class: "text", r#type: "button", disabled: busy(), onclick: cancel, {words.tr("Cancel")} }
            }
        }
    }
}

/// Right after asking for the deletion nobody has said yet how long the wait is.
async fn learn_days() {
    match refresh(&consume_context::<Api>()).await {
        Ok(_) => {}
        Err(error) if ended(&error) => {}
        Err(error) => tracing::warn!(%error, "could not learn when the account is deleted"),
    }
}

#[cfg(test)]
mod tests {
    use renar_model_i18n::Lang;

    use super::when;

    #[test]
    fn the_wait_is_said_in_words() {
        let said = |days| when(days, Lang::English);
        assert_eq!(
            said(Some(1)),
            "This account will be permanently deleted in 1 day."
        );
        assert_eq!(
            said(Some(12)),
            "This account will be permanently deleted in 12 days."
        );
        for unknown in [None, Some(0), Some(-1)] {
            assert_eq!(
                said(unknown),
                "This account is scheduled for permanent deletion."
            );
        }
    }
}
