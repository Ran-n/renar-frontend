/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:32.326771
+ Revised: 	2026/12/28 00:25:38.503372
*/

//! Reading and saving the account, and telling the whole app.

use dioxus::prelude::*;
use renar_model_api::{ProfileUpdate, User};
use renar_platform_api::{Api, ApiError};
use renar_ui_auth::code_sent;
use renar_ui_shared::{Account, Change, Changes};

use crate::edit::waits;

/// Asks the server who the reader is now, and tells the whole app.
///
/// # Errors
/// [`ApiError`] when the server can't say; what was known stays.
pub async fn refresh() -> Result<(), ApiError> {
    let (_, other_language) = renar_ui_auth::refresh(&consume_context::<Api>()).await?;
    if other_language {
        consume_context::<Changes>().note(Change::Everything); // titles are in the reader's language
    }
    Ok(())
}

/// Saves the profile's fields that are set, and tells the whole app what the server kept. It goes on when the screen
/// that asked is left, after what was saved before it.
///
/// # Errors
/// [`ApiError`] when it wasn't saved.
pub fn save(change: ProfileUpdate) -> impl Future<Output = Result<User, ApiError>> {
    let account = consume_context::<Account>();
    let language = change.language.is_some().then(|| account.language_leaves());
    renar_ui_auth::save(move |api| async move {
        let answer = api.update_profile(&change).await;
        drop(language);
        // to the current address, which allows the change first
        answer.inspect(|user| {
            if waits(user, change.email.as_ref()) {
                code_sent(user);
            }
        })
    })
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_model_i18n::Lang;
    use renar_ui_auth::language_change;
    use renar_ui_shared::testing::{settle, use_app};
    use renar_ui_shared::{Account, Toasts};

    use super::save;

    const STACK: usize = 256 * 1024;

    #[test]
    fn a_save_goes_on_after_its_screen_is_left_and_says_that_it_failed() {
        fn app() -> Element {
            use_app();
            rsx! {}
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        dom.in_scope(ScopeId::APP, || {
            // whoever waited for it is gone
            drop(save(language_change(Lang::Galician)));
            assert!(consume_context::<Account>().awaits_language());
        });
        settle(&mut dom);
        dom.in_scope(ScopeId::APP, || {
            assert!(!consume_context::<Account>().awaits_language());
            assert!(consume_context::<Toasts>().now().is_some());
        });
    }

    /// A save is work inside work, and Windows gave the app 1 MB for all of it: pressing "Save" ended it.
    #[test]
    fn a_save_fits_in_a_small_stack() {
        fn app() -> Element {
            use_app();
            rsx! {}
        }
        async fn pressed() {
            drop(save(language_change(Lang::Galician)).await);
        }
        let save_once = || {
            let mut dom = VirtualDom::new(app);
            dom.rebuild_in_place();
            dom.in_scope(ScopeId::APP, || spawn(pressed()));
            settle(&mut dom);
        };
        let small = std::thread::Builder::new().stack_size(STACK);
        small
            .spawn(save_once)
            .expect("a thread")
            .join()
            .expect("it fits");
    }
}
