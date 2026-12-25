/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 00:06:39.054750
+ Revised: 	2026/12/25 01:41:26.773332
*/

//! The saved session's token, in the system's secret store (platform/vault). A store that refuses is logged: the reader
//! can still use the app, and signs in again at the next start.

use renar_platform_vault::Secret;

const SESSION: Secret = Secret("session");

/// The saved token, if there is one.
pub fn load() -> Option<String> {
    SESSION.load().unwrap_or_else(|error| {
        tracing::error!(%error, "could not read the saved session");
        None
    })
}

/// Saves `token` for the next start.
pub fn save(token: &str) {
    if let Err(error) = SESSION.save(token) {
        tracing::error!(%error, "could not save the session");
    }
}

/// Forgets the saved token.
pub fn forget() {
    if let Err(error) = SESSION.forget() {
        tracing::error!(%error, "could not delete the saved session");
    }
}
