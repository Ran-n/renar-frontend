/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:08.622072
+ Revised: 	2026/12/28 05:36:13.956391
*/

//! The account as the server last answered it, kept for a start the server can't answer. It is personal, so it is in the
//! system's secret store; only which screen to open is with the settings, as the first frame needs it at once.

use renar_model_api::User;
use renar_platform_settings::Settings;
use renar_platform_vault::{Secret, later, settle};
use renar_ui_shared::Screen;

use crate::account::first_screen;

const ACCOUNT: Secret = Secret("account");
const OPENS_HOME: &str = "renar.opens_home";

/// Keeps `user` for the next start. The secret store is written in the background.
pub fn save(user: &User, settings: &Settings) {
    settings.set(OPENS_HOME, &(first_screen(user) == Screen::Home));
    let text = match serde_json::to_string(user) {
        Ok(text) => text,
        Err(error) => return tracing::warn!(%error, "the account couldn't be written down"),
    };
    if cfg!(test) {
        return; // the store is this computer's own
    }
    later(move || {
        if let Err(error) = ACCOUNT.save(&text) {
            tracing::warn!(%error, "could not keep the account for a start without the server");
        }
    });
}

/// The account kept, if there is one that can be read.
#[must_use]
pub fn load() -> Option<User> {
    settle();
    let text = ACCOUNT.load().unwrap_or_else(|error| {
        tracing::warn!(%error, "could not read the account kept");
        None
    })?;
    // the place, not the text: it is about a person
    let known = serde_json::from_str(&text);
    known
        .inspect_err(|error| {
            tracing::warn!(column = error.column(), "the account kept can't be read");
        })
        .ok()
}

/// Forgets it: signed out.
pub fn forget(settings: &Settings) {
    settings.remove(OPENS_HOME);
    later(|| {
        if let Err(error) = ACCOUNT.erase() {
            tracing::error!(%error, "could not forget the account kept");
        }
    });
}

/// The screen a saved session opens with, before anything answers.
#[must_use]
pub fn opening_screen(settings: &Settings) -> Screen {
    if settings.get(OPENS_HOME).unwrap_or(false) {
        Screen::Home
    } else {
        Screen::Library
    }
}
