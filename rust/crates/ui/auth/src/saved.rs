/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:08.901950
+ Revised: 	2026/12/25 03:01:19.553095
*/

//! What the screens that ask for a password or a code, or save the account, need after the server's answer.

use dioxus::prelude::*;
use renar_model_api::User;
use renar_platform_settings::Settings;
use renar_ui_shared::Account;

use crate::account::remember;
use crate::confirm::Target;

/// Takes the account as a save answered it.
pub fn remember_saved(saved: User) {
    let account = consume_context::<Account>();
    account.note_save();
    let known = account.now();
    let _ = remember(&with_days(saved, known.as_ref()));
}

/// Notes that saving `user`'s new address just sent a code to the current one, so the confirmation screen waits for it.
pub fn code_sent(user: &User) {
    Target::of(user).sent(&consume_context::<Settings>());
}

/// Only asking who is signed in answers the days left, so a save keeps the ones last `known`.
fn with_days(saved: User, known: Option<&User>) -> User {
    let known = known.filter(|known| known.id == saved.id);
    let deletion = known.filter(|_| saved.deletion_requested_at.is_some());
    let grace = known.filter(|_| !saved.email_confirmed);
    User {
        grace_days_remaining: saved
            .grace_days_remaining
            .or_else(|| grace.and_then(|known| known.grace_days_remaining)),
        deletion_grace_days_remaining: saved
            .deletion_grace_days_remaining
            .or_else(|| deletion.and_then(|known| known.deletion_grace_days_remaining)),
        ..saved
    }
}

/// Puts the cursor back in the open screen's field inside `.auth-again`, for another try after a refused one: a press
/// on the button took it away.
pub fn type_again() {
    document::eval(
        "const field = document.querySelector('.layer:not(.under) .auth-again input'); if (field) field.focus();",
    );
}

#[cfg(test)]
mod tests {
    use renar_model_api::User;

    use super::with_days;

    fn waiting(id: i64, days: Option<i32>) -> User {
        User {
            id,
            grace_days_remaining: days,
            ..User::default()
        }
    }

    #[test]
    fn a_save_keeps_the_days_left_of_the_same_unconfirmed_account() {
        let known = waiting(1, Some(3));
        let days = |saved| with_days(saved, Some(&known)).grace_days_remaining;
        assert_eq!(days(waiting(1, None)), Some(3));
        assert_eq!(days(waiting(1, Some(2))), Some(2));
        assert_eq!(days(waiting(2, None)), None);
        let confirmed = User {
            email_confirmed: true,
            ..waiting(1, None)
        };
        assert_eq!(days(confirmed), None);
    }

    #[test]
    fn a_deletion_taken_back_has_no_days_left() {
        let known = User {
            deletion_grace_days_remaining: Some(9),
            ..waiting(1, None)
        };
        let saved = with_days(waiting(1, None), Some(&known));
        assert_eq!(saved.deletion_grace_days_remaining, None);
    }
}
