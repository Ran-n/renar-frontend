/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:08.901950
+ Revised: 	2026/12/28 00:25:38.574620
*/

//! What the screens that ask for a password or a code, or save the account, need after the server's answer.

use dioxus::prelude::*;
use renar_model_api::User;
use renar_platform_api::{Api, ApiError};
use renar_platform_settings::Settings;
use renar_ui_shared::{Account, Toasts, Words};

use crate::account::{ended, remember};
use crate::confirm::Target;

/// Takes the account as a save answered it. Answers it whole.
#[must_use]
pub fn remember_saved(saved: User) -> User {
    let account = consume_context::<Account>();
    account.note_save();
    let user = with_days(saved, account.now().as_ref());
    let _ = remember(&user);
    user
}

/// Sends a change of the account, after the ones asked for before it and to the end wherever the reader goes, and takes
/// the account as the server answers it. A failure nobody waits for any more is told here.
///
/// # Errors
/// [`ApiError`] when it wasn't saved.
pub fn save<F, S>(send: S) -> impl Future<Output = Result<User, ApiError>> + use<F, S>
where
    F: Future<Output = Result<User, ApiError>> + 'static,
    S: FnOnce(Api) -> F,
{
    let sending = Box::pin(send(consume_context::<Api>()));
    in_turn(async { sending.await.map(remember_saved) })
}

/// As [`save`], for a caller that takes the account over itself.
///
/// # Errors
/// As [`save`].
pub fn in_turn<F>(sending: F) -> impl Future<Output = Result<User, ApiError>> + use<F>
where
    F: Future<Output = Result<User, ApiError>> + 'static,
{
    let account = consume_context::<Account>();
    let reader = account.now().map(|user| user.id);
    let work = async move {
        let now = account.now().map(|user| user.id);
        // it waited while somebody else signed in
        if reader.is_some() && now != reader {
            return Err(ApiError::SessionOver);
        }
        sending.await
    };
    let saving = account.turns().outlive_or(work, unheard);
    async { saving.await.unwrap_or(Err(ApiError::SessionOver)) }
}

fn unheard(answer: Result<User, ApiError>) {
    let Err(error) = answer else { return };
    if !ended(&error) {
        consume_context::<Toasts>().complain(consume_context::<Words>().error(&error));
    }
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
    use std::cell::RefCell;
    use std::rc::Rc;

    use dioxus::prelude::*;
    use renar_model_api::User;
    use renar_model_i18n::Lang;
    use renar_platform_api::ApiError;
    use renar_platform_settings::Settings;
    use renar_ui_shared::testing::{settle, use_app};
    use renar_ui_shared::{Account, Screen, Theme, Toasts, Words};

    use super::{in_turn, remember_saved, save, with_days};
    use crate::kept::opening_screen;

    /// An app where the account `id` is signed in.
    fn signed_in(id: i64) -> VirtualDom {
        fn app() -> Element {
            use_app();
            let settings = use_context_provider(Settings::default);
            use_context_provider(|| Signal::new(Theme::saved(&settings)));
            rsx! {}
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        dom.in_scope(ScopeId::APP, || {
            consume_context::<Account>().set(Some(waiting(id, None)));
        });
        dom
    }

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

    /// After the first tour the app went on opening on the library.
    #[test]
    fn a_save_is_kept_for_the_next_start() {
        let dom = signed_in(1);
        dom.in_scope(ScopeId::APP, || {
            let settings = consume_context::<Settings>();
            assert_eq!(opening_screen(&settings), Screen::Library);
            let _ = remember_saved(User {
                has_seen_welcome: true,
                home_on_launch: true,
                ..waiting(1, None)
            });
            assert_eq!(opening_screen(&settings), Screen::Home);
        });
    }

    #[test]
    fn a_language_just_picked_is_not_undone_by_another_save() {
        let dom = signed_in(1);
        dom.in_scope(ScopeId::APP, || {
            let (account, words) = (consume_context::<Account>(), consume_context::<Words>());
            words.speak(Lang::Galician);
            let older = |name: &str| User {
                username: name.into(),
                language: "es".into(),
                ..waiting(1, None)
            };
            let on_its_way = account.language_leaves();
            let _ = remember_saved(older("one"));
            assert_eq!(words.lang(), Lang::Galician);
            drop(on_its_way);
            let _ = remember_saved(older("two"));
            assert_eq!(words.lang(), Lang::Spanish);
        });
    }

    #[test]
    fn a_failure_nobody_waits_for_is_told() {
        let mut dom = signed_in(1);
        dom.in_scope(ScopeId::APP, || {
            drop(save(|_| async { Err(ApiError::Unreachable) }));
        });
        settle(&mut dom);
        dom.in_scope(ScopeId::APP, || {
            assert!(consume_context::<Toasts>().now().is_some());
        });
    }

    #[test]
    fn a_save_never_reaches_the_account_that_signed_in_after_it() {
        let mut dom = signed_in(1);
        let heard = Rc::new(RefCell::new(Vec::new()));
        let send = |id| {
            let heard = heard.clone();
            in_turn(async move {
                heard.borrow_mut().push(id);
                Ok(waiting(id, None))
            })
        };
        dom.in_scope(ScopeId::APP, || {
            drop(send(1));
            consume_context::<Account>().set(Some(waiting(2, None)));
            drop(send(2));
        });
        settle(&mut dom);
        assert_eq!(*heard.borrow(), [2]);
    }
}
