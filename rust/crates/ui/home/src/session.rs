/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:29.819509
+ Revised: 	2026/12/25 02:50:29.819509
*/

//! What Home's screens share about the signed-in reader: noting the server's word on them, and work that goes on when
//! the part of the screen that started it is gone.

use dioxus::core::{Runtime, ScopeId};
use dioxus::prelude::*;
use renar_model_api::User;
use renar_platform_api::ApiError;
use renar_ui_shared::{Account, Theme};

/// Whether `error` only says that the session is over. It signs the reader out, and nothing is shown for it.
pub fn is_over(error: &ApiError) -> bool {
    matches!(error, ApiError::SessionOver) || renar_ui_auth::ended(error)
}

/// `saved`, the answer to a change of settings, which leaves out the days left to confirm the address: they stay as
/// they were `before`.
pub fn completed(saved: User, before: Option<&User>) -> User {
    let same = before.filter(|before| before.id == saved.id);
    let days = same.and_then(|before| before.grace_days_remaining);
    User {
        grace_days_remaining: saved.grace_days_remaining.or(days),
        ..saved
    }
}

/// Runs `work` for as long as the part of the app `scope` names is there.
pub fn spawn_in(scope: ScopeId, work: impl Future<Output = ()> + 'static) {
    Runtime::current().in_scope(scope, || {
        spawn(work);
    });
}

/// Runs `work` until the app closes, whatever screen is left meanwhile. The app's contexts are at hand in it.
pub fn spawn_in_app(work: impl Future<Output = ()> + 'static) {
    spawn_in(consume_context::<Signal<Theme>>().origin_scope(), work);
}

/// Takes the server's newest word on the reader.
pub fn note(user: User) {
    consume_context::<Account>().set(Some(user));
}

#[cfg(test)]
mod tests {
    use renar_model_api::User;

    use super::completed;

    fn user(id: i64, grace_days_remaining: Option<i32>) -> User {
        User {
            id,
            grace_days_remaining,
            ..User::default()
        }
    }

    #[test]
    fn saving_a_setting_keeps_the_days_left_of_the_same_account_only() {
        let before = user(1, Some(3));
        assert_eq!(completed(user(1, None), Some(&before)), before);
        assert_eq!(completed(user(2, None), Some(&before)), user(2, None));
        assert_eq!(completed(user(1, Some(2)), Some(&before)), user(1, Some(2)));
        assert_eq!(completed(user(1, None), None), user(1, None));
    }
}
