/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:07.588161
+ Revised: 	2026/12/25 03:01:19.511977
*/

//! What happens when an account comes, changes or goes, wherever that starts.

use dioxus::prelude::*;
use renar_model_api::{ProfileUpdate, User};
use renar_model_i18n::Lang;
use renar_platform_api::{Api, ApiError};
use renar_platform_settings::Settings;
use renar_ui_shared::{Account, LANGUAGE, Nav, Screen, Theme, Words};

use crate::confirm::{Target, stamp};
use crate::draft::draft;
use crate::kept;
use crate::welcome::landing;

/// Goes on once the server accepted somebody: takes the account over and opens its first screen. The language picked
/// before signing in becomes the account's.
///
/// # Errors
/// [`ApiError`] when the account can't be read; the session is there, so trying again needs only this.
pub async fn go_in(api: &Api) -> Result<(), ApiError> {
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

/// Asks the server who is signed in and takes its word over, unless something was saved meanwhile: the answer is then
/// older than what is known. Answers the account, and whether the app now speaks another language.
///
/// # Errors
/// [`ApiError`] as asking answers it.
pub async fn refresh(api: &Api) -> Result<(User, bool), ApiError> {
    let account = consume_context::<Account>();
    let saves = account.saves();
    let user = api.me().await?;
    let other_language = account.saves() == saves && remember(&user);
    Ok((user, other_language))
}

async fn with_language(api: &Api, user: User, picked: Lang) -> User {
    if user.language == picked.code() {
        return user;
    }
    let change = ProfileUpdate {
        language: Some(picked.code().to_owned()),
        ..ProfileUpdate::default()
    };
    match api.update_profile(&change).await {
        // a save doesn't answer the days left to confirm the address
        Ok(saved) => User {
            grace_days_remaining: saved.grace_days_remaining.or(user.grace_days_remaining),
            ..saved
        },
        Err(error) => {
            tracing::warn!(%error, "the account couldn't be told its language");
            User {
                language: picked.code().to_owned(),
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
    speak_like(user, &settings)
}

fn had_a_change(before: Option<&User>, user: &User, settings: &Settings) -> bool {
    let known = before.is_some_and(|before| before.pending_email.is_some());
    known || Target::of(user).is_at_second_step(stamp::last(settings).as_ref())
}

fn speak_like(user: &User, settings: &Settings) -> bool {
    let words = consume_context::<Words>();
    match Lang::from_code(&user.language) {
        Some(lang) if lang != words.lang() => {
            settings.set(LANGUAGE, &lang.code());
            words.speak(lang);
            true
        }
        _ => false,
    }
}

/// Ends the session on this device and returns to signing in: nothing of this account may reach the next one.
pub fn sign_out() {
    consume_context::<Api>().sign_out();
    let settings = consume_context::<Settings>();
    stamp::forget(&settings);
    kept::forget(&settings);
    consume_context::<Account>().set(None);
    draft().set_name("");
    consume_context::<Nav>().go(Screen::SignIn);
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
