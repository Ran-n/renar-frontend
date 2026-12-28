/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:07.588161
+ Revised: 	2026/12/28 05:51:16.945751
*/

//! What happens when an account comes, changes or goes, wherever that starts.

use std::time::Duration;

use dioxus::prelude::*;
use renar_model_api::{ProfileUpdate, User};
use renar_model_i18n::Lang;
use renar_platform_api::{Api, ApiError};
use renar_platform_settings::Settings;
use renar_ui_shared::{
    Account, Nav, Screen, Theme, Words, forget_half_done, outlive, speak_like_the_account, unsent,
};

use crate::confirm::{Target, stamp};
use crate::draft::draft;
use crate::kept;
use crate::welcome::landing;

/// How long signing out waits for what the reader did last.
const LAST_WRITES: Duration = Duration::from_secs(4);

/// Goes on once the server accepted somebody: takes the account over and opens its first screen. The language picked
/// before signing in becomes the account's.
///
/// # Errors
/// [`ApiError`] when the account can't be read; the session is there, so trying again needs only this.
pub async fn go_in(api: &Api) -> Result<(), ApiError> {
    consume_context::<Settings>().note_sign_in();
    let user = match api.me().await {
        // the server took the password and then not the session: nobody is signed in
        Err(error) if error.is_signed_out() => {
            api.sign_out();
            return Err(ApiError::SessionOver);
        }
        answer => answer?,
    };
    let picked = consume_context::<Words>().lang();
    let user = with_language(api, user, picked).await;
    let _ = remember(&user);
    consume_context::<Nav>().go(first_screen(&user));
    Ok(())
}

/// Where an account starts: the welcome tour until it has seen it.
#[must_use]
pub const fn first_screen(user: &User) -> Screen {
    if user.has_seen_welcome {
        landing(user)
    } else {
        Screen::Welcome
    }
}

/// The moment the server is asked who the reader is. What is saved while the question is on its way is newer than its
/// answer.
#[derive(Debug, Clone, Copy)]
pub struct Asked {
    saves: u64,
}

impl Asked {
    /// Now: before the request.
    #[must_use]
    pub fn now() -> Self {
        let saves = consume_context::<Account>().saves();
        Self { saves }
    }

    /// Takes over `user`, the answer, unless something was saved meanwhile, here and for the next start. Whether the app
    /// now speaks another language.
    #[must_use]
    pub fn take(self, user: &User) -> bool {
        consume_context::<Account>().saves() == self.saves && remember(user)
    }
}

/// Asks the server who is signed in and takes its word over, unless something was saved meanwhile: the answer is then
/// older than what is known. Answers the account, and whether the app now speaks another language.
///
/// # Errors
/// [`ApiError`] as asking answers it.
pub async fn refresh(api: &Api) -> Result<(User, bool), ApiError> {
    let asked = Asked::now();
    let user = api.me().await?;
    let other_language = asked.take(&user);
    Ok((user, other_language))
}

/// What tells the account that its reader picked `lang`.
#[must_use]
pub fn language_change(lang: Lang) -> ProfileUpdate {
    ProfileUpdate {
        language: Some(lang.server_code().to_owned()),
        ..ProfileUpdate::default()
    }
}

async fn with_language(api: &Api, user: User, picked: Lang) -> User {
    if user.language == picked.server_code() {
        return user;
    }
    let change = language_change(picked);
    match api.update_profile(&change).await {
        // a save doesn't answer the days left to confirm the address
        Ok(saved) => User {
            grace_days_remaining: saved.grace_days_remaining.or(user.grace_days_remaining),
            ..saved
        },
        Err(error) => {
            tracing::warn!(%error, "the account couldn't be told its language");
            User {
                language: picked.server_code().to_owned(),
                ..user
            }
        }
    }
}

/// Takes the server's newest word on the signed-in account: who it is, its language and its theme. Answers whether the
/// language changed.
#[must_use]
pub fn remember(user: &User) -> bool {
    let (account, settings) = (consume_context::<Account>(), consume_context::<Settings>());
    let before = account.now().filter(|before| before.id == user.id);
    if user.pending_email.is_none() && had_a_change(before.as_ref(), user, &settings) {
        stamp::forget(&settings); // confirmed or cancelled, here or elsewhere: its codes went with it
    }
    if account.now().as_ref() != Some(user) {
        kept::save(user, &settings);
    }
    account.set(Some(user.clone()));
    let mut theme = consume_context::<Signal<Theme>>();
    let new = theme.peek().of_account(user);
    if let Some(new) = new {
        new.save(&settings);
        theme.set(new);
    }
    // a language on its way to the account is newer than the one it still has
    !account.awaits_language() && speak_like_the_account(&user.language)
}

/// Changes the signed-in account as the server was just told to, where its answer doesn't bring the account. It is kept
/// for the next start too.
pub fn amend(change: impl FnOnce(&mut User)) {
    let (account, settings) = (consume_context::<Account>(), consume_context::<Settings>());
    let Some(before) = account.now() else { return };
    let mut user = before.clone();
    change(&mut user);
    if user != before {
        account.note_save();
        kept::save(&user, &settings);
        account.set(Some(user));
    }
}

fn had_a_change(before: Option<&User>, user: &User, settings: &Settings) -> bool {
    let known = before.is_some_and(|before| before.pending_email.is_some());
    known || Target::of(user).is_at_second_step(stamp::last(settings).as_ref())
}

/// The reader signs out: what they did last is sent first, which without the session would be lost.
pub fn leave() {
    let (unsent, api) = (unsent(), consume_context::<Api>());
    unsent.send();
    if !unsent.is_waiting(&api) {
        return sign_out();
    }
    let account = consume_context::<Account>();
    let reader = move || account.now().map(|user| user.id);
    let leaves = reader();
    drop(outlive(async move {
        unsent.settle(&api, LAST_WRITES).await;
        // the server may have ended the session meanwhile, and somebody else come in
        if api.has_session() && reader() == leaves {
            sign_out();
        }
    }));
}

/// Ends the session on this device and returns to signing in: nothing of this account may reach the next one.
pub fn sign_out() {
    consume_context::<Api>().sign_out();
    let settings = consume_context::<Settings>();
    stamp::forget(&settings);
    kept::forget(&settings);
    consume_context::<Account>().set(None);
    draft().forget();
    forget_half_done();
    consume_context::<Nav>().go(Screen::SignIn);
}

/// Ends a session that a sign-in left half way: nobody saw its recovery codes, and the next start would open the
/// account without them.
pub fn end_half_session() {
    let api = consume_context::<Api>();
    if !api.has_session() {
        return;
    }
    if consume_context::<Account>().now().is_some() {
        sign_out(); // it took the place of the session of whoever signed in meanwhile
    } else {
        api.sign_out();
    }
}

/// Signs out when `error` says that the server ended the session. Answers whether nothing else is to be shown: also when
/// the answer belongs to a session left meanwhile.
#[must_use]
pub fn ended(error: &ApiError) -> bool {
    if error.is_signed_out() {
        sign_out();
        return true;
    }
    *error == ApiError::SessionOver
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_model_api::User;
    use renar_model_i18n::Lang;
    use renar_platform_settings::Settings;
    use renar_ui_shared::testing::use_app;
    use renar_ui_shared::{Account, Screen, Theme};

    use super::{Asked, language_change};
    use crate::kept::opening_screen;

    #[test]
    fn an_answer_is_kept_for_the_next_start_unless_a_save_is_newer() {
        fn app() -> Element {
            use_app();
            use_context_provider(Settings::default);
            use_context_provider(|| Signal::new(Theme::saved(&Settings::default())));
            rsx! {}
        }
        let named = |name: &str, opens_home| User {
            username: name.into(),
            has_seen_welcome: true,
            home_on_launch: opens_home,
            language: "en".into(),
            ..User::default()
        };
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        dom.in_scope(ScopeId::APP, || {
            let (account, settings) = (consume_context::<Account>(), consume_context::<Settings>());
            let known = || account.now().map(|user| user.username);
            let asked = Asked::now();
            let _ = asked.take(&named("asked", true));
            assert_eq!(known().as_deref(), Some("asked"));
            assert_eq!(opening_screen(&settings), Screen::Home);
            account.note_save();
            let _ = asked.take(&named("older", false));
            assert_eq!(known().as_deref(), Some("asked"));
            assert_eq!(opening_screen(&settings), Screen::Home);
        });
    }

    #[test]
    fn the_account_hears_a_language_the_server_knows() {
        let sent = |lang| language_change(lang).language;
        assert_eq!(sent(Lang::Brazilian).as_deref(), Some("pt"));
        assert_eq!(sent(Lang::Portuguese).as_deref(), Some("pt"));
        assert_eq!(sent(Lang::Galician).as_deref(), Some("gl"));
    }
}
