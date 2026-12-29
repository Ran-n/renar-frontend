/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/29 20:30:04.239683
+ Revised: 	2026/12/29 21:51:38.284505
*/

//! The browser's own storage for this site. Unlike a system's store, it is no vault: a script of the page can read it,
//! so the page runs no script but the app's (`_headers`).

use web_sys::Storage;

use crate::VaultError;

const PLACE: &str = "renar.vault.";

fn storage() -> Result<Storage, VaultError> {
    let storage = web_sys::window().and_then(|window| window.local_storage().ok().flatten());
    storage.ok_or_else(|| VaultError::Store("the browser keeps nothing for this site".into()))
}

fn refused(error: impl std::fmt::Debug) -> VaultError {
    VaultError::Store(format!("{error:?}"))
}

pub fn load(name: &str) -> Result<Option<String>, VaultError> {
    storage()?
        .get_item(&format!("{PLACE}{name}"))
        .map_err(refused)
}

pub fn save(name: &str, value: &str) -> Result<(), VaultError> {
    storage()?
        .set_item(&format!("{PLACE}{name}"), value)
        .map_err(refused)
}

pub fn forget(name: &str) -> Result<(), VaultError> {
    storage()?
        .remove_item(&format!("{PLACE}{name}"))
        .map_err(refused)
}
