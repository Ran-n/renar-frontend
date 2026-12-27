/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:29.819509
+ Revised: 	2026/12/27 23:47:01.273289
*/

//! What Home's screens share about the signed-in reader: noting the server's word on them, and work that goes on when
//! the part of the screen that started it is gone.

use dioxus::prelude::*;
use renar_model_api::User;
use renar_platform_api::ApiError;
use renar_ui_shared::{Account, Theme, spawn_in};

/// Whether `error` only says that the session is over. It signs the reader out, and nothing is shown for it.
pub fn is_over(error: &ApiError) -> bool {
    matches!(error, ApiError::SessionOver) || renar_ui_auth::ended(error)
}

/// Runs `work` until the app closes, whatever screen is left meanwhile. The app's contexts are at hand in it.
pub fn spawn_in_app(work: impl Future<Output = ()> + 'static) {
    spawn_in(consume_context::<Signal<Theme>>().origin_scope(), work);
}

/// The moment the server is asked who the reader is. What is saved while the question is on its way is newer than its
/// answer.
#[derive(Debug, Clone, Copy)]
pub struct Asked {
    saves: u64,
}

impl Asked {
    /// Now: before the request.
    pub fn now() -> Self {
        let saves = consume_context::<Account>().saves();
        Self { saves }
    }

    /// Takes over `user`, the answer, unless something was saved meanwhile.
    pub fn take(self, user: User) {
        let account = consume_context::<Account>();
        if account.saves() == self.saves {
            account.set(Some(user));
        }
    }
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_model_api::User;
    use renar_ui_shared::Account;
    use renar_ui_shared::testing::use_app;

    use super::Asked;

    #[test]
    fn an_answer_older_than_a_save_is_left_out() {
        fn app() -> Element {
            use_app();
            rsx! {}
        }
        let named = |name: &str| User {
            username: name.into(),
            ..User::default()
        };
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        dom.in_scope(ScopeId::APP, || {
            let account = consume_context::<Account>();
            let known = || account.now().map(|user| user.username);
            let asked = Asked::now();
            asked.take(named("asked"));
            assert_eq!(known().as_deref(), Some("asked"));
            account.note_save();
            account.set(Some(named("saved")));
            asked.take(named("asked"));
            assert_eq!(known().as_deref(), Some("saved"));
        });
    }
}
