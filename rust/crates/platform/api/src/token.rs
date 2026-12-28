/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 00:06:39.054750
+ Revised: 	2026/12/28 05:36:12.443868
*/

//! The saved session's token, in the system's secret store (platform/vault). A store that refuses is logged: the reader
//! can still use the app, and signs in again at the next start.

use renar_platform_vault::{Secret, later, settle};

const SESSION: Secret = Secret("session");

/// The saved token, if there is one.
pub fn load() -> Option<String> {
    settle();
    SESSION.load().unwrap_or_else(|error| {
        tracing::error!(%error, "could not read the saved session");
        None
    })
}

/// Saves `token` for the next start, in the background.
pub fn save(token: String) {
    later(move || {
        if let Err(error) = SESSION.save(&token) {
            tracing::error!(%error, "could not save the session");
        }
    });
}

/// Forgets the saved token, in the background: one left behind would sign the next start in again.
pub fn forget() {
    later(|| {
        if let Err(error) = SESSION.erase() {
            tracing::error!(%error, "could not delete the saved session: the next start signs in again");
        }
    });
}
