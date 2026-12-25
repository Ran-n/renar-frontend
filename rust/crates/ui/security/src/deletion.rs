/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:10.429530
+ Revised: 	2026/12/25 02:17:10.429530
*/

//! Asking for the account to be deleted. It happens after a wait, and until then the profile offers to cancel it.

use dioxus::prelude::*;
use jiff::Timestamp;
use renar_model_api::User;
use renar_model_i18n::fill;
use renar_platform_api::Api;
use renar_ui_auth::ended;
use renar_ui_shared::{
    Account, Dialog, Icon, IconButton, Nav, Problem, Screen, Symbol, Toasts, Words, use_words,
};

#[derive(Clone, Copy, PartialEq)]
struct Deletion {
    typed: Signal<String>,
    busy: Signal<bool>,
    problem: Signal<String>,
    words: Words,
}

impl Deletion {
    fn ask(mut self, onclose: EventHandler) {
        if *self.busy.peek() {
            return;
        }
        let account = consume_context::<Account>();
        if account
            .now()
            .is_none_or(|user| self.typed.peek().trim() != user.username)
        {
            self.problem
                .set(self.words.tr("Username does not match").to_owned());
            return;
        }
        self.busy.set(true);
        self.problem.set(String::new());
        spawn(async move {
            let done = consume_context::<Api>().request_deletion().await;
            self.busy.set(false);
            match done {
                Ok(()) => self.asked(onclose),
                Err(error) if ended(&error) => {}
                Err(error) => self.problem.set(self.words.error(&error)),
            }
        });
    }

    /// The session goes on, so the profile opens, where it can be cancelled.
    fn asked(self, onclose: EventHandler) {
        let account = consume_context::<Account>();
        let (toasts, nav) = (consume_context::<Toasts>(), consume_context::<Nav>());
        account.set(account.now().map(leaving));
        toasts.say(
            self.words
                .tr("Account scheduled for deletion — you can cancel any time before then"),
        );
        onclose.call(());
        nav.go(Screen::Profile);
    }
}

/// `user` with the deletion just asked for. The server's answer doesn't say how long the wait is.
fn leaving(user: User) -> User {
    User {
        deletion_requested_at: Some(Timestamp::now()),
        deletion_grace_days_remaining: None,
        ..user
    }
}

/// Explains what is deleted and asks for the username as a confirmation.
#[component]
pub fn DeleteAccount(onclose: EventHandler) -> Element {
    let words = use_words();
    let account = use_context::<Account>();
    let deletion = Deletion {
        typed: use_signal(String::new),
        busy: use_signal(|| false),
        problem: use_signal(String::new),
        words,
    };
    let mut typed = deletion.typed;
    let username = account.user().map(|user| user.username).unwrap_or_default();
    rsx! {
        Dialog { title: words.tr("Delete account?"), onclose,
            actions: rsx! {
                IconButton { symbol: Symbol::Clear, label: "Cancel", onclick: move |_| onclose.call(()) }
                span { class: "security-danger",
                    Act { symbol: Symbol::Delete, name: words.tr("Delete forever"), busy: (deletion.busy)(),
                        onact: move |()| deletion.ask(onclose),
                    }
                }
            },
            p { {words.tr("Your account, library, episode history, comments and follows will be deleted after a waiting period. Until it ends, you can cancel from your profile.")} }
            // Enter does nothing: only the button deletes
            label { class: "field",
                span { {fill(words.tr(r#"Type "{username}" to confirm"#), &[("username", &username)])} }
                input { r#type: "text", autocomplete: "off", autocapitalize: "none", spellcheck: "false",
                    initial_value: "", oninput: move |event| typed.set(event.value()),
                }
            }
            Problem { text: (deletion.problem)() }
        }
    }
}

/// A dialog's button that sends something: an icon named by `name`, already translated.
#[component]
pub(crate) fn Act(symbol: Symbol, name: &'static str, busy: bool, onact: EventHandler) -> Element {
    rsx! {
        button { class: "icon-button", r#type: "button", aria_label: name, aria_busy: busy, disabled: busy,
            onclick: move |_| onact.call(()),
            Icon { symbol }
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::User;

    use super::leaving;

    #[test]
    fn an_account_being_deleted_doesn_t_guess_the_days_left() {
        let user = leaving(User {
            deletion_grace_days_remaining: Some(3),
            ..User::default()
        });
        assert!(user.deletion_requested_at.is_some());
        assert_eq!(user.deletion_grace_days_remaining, None);
    }
}
