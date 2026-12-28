/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:29.819509
+ Revised: 	2026/12/28 05:51:19.284948
*/

//! What Home's screens share about the signed-in reader: noting the server's word on them, and work that goes on when
//! the part of the screen that started it is gone.

use dioxus::prelude::*;
use renar_model_api::User;
use renar_platform_api::ApiError;
use renar_ui_auth::Asked;
use renar_ui_shared::{Change, Changes, Theme, spawn_in};

/// Whether `error` only says that the session is over. It signs the reader out, and nothing is shown for it.
pub fn is_over(error: &ApiError) -> bool {
    matches!(error, ApiError::SessionOver) || renar_ui_auth::ended(error)
}

/// Runs `work` until the app closes, whatever screen is left meanwhile. The app's contexts are at hand in it.
pub fn spawn_in_app(work: impl Future<Output = ()> + 'static) {
    spawn_in(consume_context::<Signal<Theme>>().origin_scope(), work);
}

/// Takes over `user`, the answer to what was `asked`. The titles are in the reader's language: another one loads them all
/// again.
pub fn take_over(asked: Asked, user: &User) {
    if asked.take(user) {
        consume_context::<Changes>().note(Change::Everything);
    }
}
