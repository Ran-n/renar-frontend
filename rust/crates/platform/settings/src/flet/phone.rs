/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:42:16.783916
+ Revised: 	2026/12/28 05:36:13.035517
*/

//! The Flet app's saved session on Android, as `flutter_secure_storage` 10.0.0 (Renar 0.22) to 10.3.1 kept it: the
//! token under AES/GCM in one settings file, and that AES key, wrapped by an RSA key of the Android Keystore, in
//! another. Only the token is taken. The old copy goes once this app has a session that reads back; when anything
//! fails it stays for the next starts to try again, and the reader signs in.

use std::fs;
use std::io::{self, ErrorKind};
use std::path::Path;

use renar_platform_vault::Secret;

use super::xml::{attribute, plain};
use crate::store::contents;

/// Next to the app's own files.
const PREFS: &str = "../shared_prefs";
const VALUES: &str = "FlutterSecureStorage.xml";
const KEYS: &str = "FlutterSecureKeyStorage.xml";
/// Which ciphers it used, from 10.1 and before it.
const CIPHERS: [&str; 2] = [
    "FlutterSecureStorageConfiguration:FlutterSecureStorage.xml",
    "FlutterSecureStorageConfiguration.xml",
];
/// The plugin's prefix, then the Flet app's name for the token.
const TOKEN: &str = "VGhpcyBpcyB0aGUgcHJlZml4IGZvciBhIHNlY3VyZSBzdG9yYWdlCg_renar.token";
const KEY: &str = "AESVGhpcyBpcyB0aGUga2V5IGZvciBhIHNlY3VyZSBzdG9yYWdlIEFFUyBLZXkK";
/// Where this app keeps it (`platform/api/src/token.rs` reads the same name).
const SESSION: Secret = Secret("session");

/// The token and its key as the files hold them: encrypted, in base64.
struct Sealed {
    /// The AES key, wrapped.
    key: String,
    /// The token under that key.
    token: String,
}

/// What handing over asks of the phone. No error holds any part of a token.
pub trait Phone {
    /// This app's own session.
    fn load(&self) -> Result<Option<String>, String>;
    /// Keeps `token` as this app's session.
    fn save(&self, token: &str) -> Result<(), String>;
    /// The token in `sealed`, whose key is wrapped in `key`.
    fn open(&self, key: &str, sealed: &str) -> Result<String, String>;
    /// Deletes the old app's keys from the Keystore.
    fn forget_keys(&self) -> Result<(), String>;
}

/// The phone the app runs on.
pub struct ThisPhone;

impl Phone for ThisPhone {
    fn load(&self) -> Result<Option<String>, String> {
        SESSION.load().map_err(|error| error.to_string())
    }

    fn save(&self, token: &str) -> Result<(), String> {
        SESSION.save(token).map_err(|error| error.to_string())
    }

    #[cfg(target_os = "android")]
    fn open(&self, key: &str, sealed: &str) -> Result<String, String> {
        super::keystore::open(key, sealed)
    }

    #[cfg(not(target_os = "android"))]
    fn open(&self, _key: &str, _sealed: &str) -> Result<String, String> {
        Err("only Android has the old app's keys".to_owned())
    }

    #[cfg(target_os = "android")]
    fn forget_keys(&self) -> Result<(), String> {
        super::keystore::forget_keys()
    }

    #[cfg(not(target_os = "android"))]
    fn forget_keys(&self) -> Result<(), String> {
        Ok(())
    }
}

/// Whether the old app's secrets lie beside `folder`: one look at the disk.
pub fn has_session(folder: &Path) -> bool {
    folder.join(PREFS).join(VALUES).is_file()
}

/// Makes the session saved beside `folder` this app's, unless it has one already. Answers whether nothing is left to
/// try.
pub fn hand_over(folder: &Path, phone: &impl Phone) -> bool {
    if !has_session(folder) {
        return true;
    }
    let prefs = folder.join(PREFS);
    match take(&prefs, phone) {
        Ok(true) => remove(&prefs, phone),
        Ok(false) => tracing::info!("the old app had no session"),
        Err(error) => {
            tracing::error!(%error, "the old app's session couldn't be taken over");
            return false;
        }
    }
    true
}

/// Deletes the old copy beside `folder` once this app has a session of its own, and never takes it over. Answers whether
/// none is left.
pub fn forget(folder: &Path, phone: &impl Phone) -> bool {
    if !has_session(folder) {
        return true;
    }
    let own = phone.load().unwrap_or_else(|error| {
        tracing::warn!(%error, "whether the app has a session isn't known");
        None
    });
    if own.is_some() {
        remove(&folder.join(PREFS), phone);
    }
    !has_session(folder)
}

/// Whether this app now has a session: its own, else the old app's.
fn take(prefs: &Path, phone: &impl Phone) -> Result<bool, String> {
    if phone.load()?.is_some() {
        tracing::info!("the app has a session of its own; the old app's isn't needed");
        return Ok(true);
    }
    let Some(sealed) = sealed(prefs).map_err(|error| error.to_string())? else {
        return Ok(false);
    };
    let token = phone.open(&sealed.key, &sealed.token)?;
    if token.is_empty() {
        return Err("it is empty".to_owned());
    }
    phone.save(&token)?;
    if phone.load()?.as_ref() != Some(&token) {
        return Err("it doesn't read back".to_owned());
    }
    tracing::info!("took over the old app's session");
    Ok(true)
}

/// The encrypted token and its key, or `None` when nobody was signed in.
fn sealed(prefs: &Path) -> io::Result<Option<Sealed>> {
    let Some(token) = text_of(&text_in(&prefs.join(VALUES))?, TOKEN) else {
        return Ok(None);
    };
    let key = text_of(&text_in(&prefs.join(KEYS))?, KEY)
        .ok_or_else(|| io::Error::other("its key is missing"))?;
    Ok(Some(Sealed { key, token }))
}

/// The text of `file`, which has to be there.
fn text_in(file: &Path) -> io::Result<String> {
    let text = contents(file)?.ok_or(ErrorKind::NotFound)?;
    Ok(String::from_utf8_lossy(&text).into_owned())
}

/// The text saved as `name` in one of Android's settings files.
fn text_of(file: &str, name: &str) -> Option<String> {
    file.split('<').find_map(|tag| {
        let (tag, inside) = tag.split_once('>')?;
        let found = tag.starts_with("string ") && attribute(tag, "name")? == name;
        found.then(|| plain(inside))
    })
}

/// Deletes the old copy, the token first. What can't be deleted is logged.
fn remove(prefs: &Path, phone: &impl Phone) {
    for name in [VALUES, KEYS].into_iter().chain(CIPHERS) {
        if let Err(error) = fs::remove_file(prefs.join(name))
            && error.kind() != ErrorKind::NotFound
        {
            tracing::warn!(%error, name, "a file of the old app's session couldn't be deleted");
        }
    }
    if let Err(error) = phone.forget_keys() {
        tracing::warn!(%error, "the old app's keys couldn't be deleted");
    }
}

#[cfg(test)]
mod tests;
