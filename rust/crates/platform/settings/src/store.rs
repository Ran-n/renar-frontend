/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:38:05.584433
+ Revised: 	2026/12/29 21:51:38.171866
*/

//! The store: a small JSON file, read once and written whole.

use std::collections::BTreeMap;
#[cfg_attr(target_family = "wasm", path = "store/browser.rs")]
#[cfg_attr(not(target_family = "wasm"), path = "store/disk.rs")]
mod kept_in;

#[cfg(not(target_family = "wasm"))]
pub(crate) use kept_in::contents;
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};

use serde::Serialize;
use serde::de::DeserializeOwned;
use serde_json::Value;

type Values = BTreeMap<String, Value>;

#[derive(Default)]
struct Kept {
    values: Values,
    /// The file doesn't have them all yet.
    #[cfg(not(target_family = "wasm"))]
    changed: bool,
}

/// What the app remembers on this device. Cheap to clone.
#[derive(Clone, Default)]
pub struct Settings(Arc<Inner>);

#[derive(Default)]
struct Inner {
    kept: Mutex<Kept>,
    /// Held while the file is written, so two changes never mix.
    #[cfg(not(target_family = "wasm"))]
    file: Mutex<Option<std::path::PathBuf>>,
}

impl PartialEq for Settings {
    fn eq(&self, other: &Self) -> bool {
        Arc::ptr_eq(&self.0, &other.0)
    }
}

impl Settings {
    /// The value of `key`, or `None` when there is none or it isn't a `T`.
    #[must_use]
    pub fn get<T: DeserializeOwned>(&self, key: &str) -> Option<T> {
        let value = self.kept().values.get(key)?.clone();
        serde_json::from_value(value)
            .inspect_err(|error| tracing::warn!(%error, key, "a saved setting can't be read"))
            .ok()
    }

    /// Remembers `value` as `key`. It counts at once and is written in the background.
    ///
    /// # Panics
    /// When `value` can't be written as JSON (a map without text keys).
    pub fn set(&self, key: &str, value: &impl Serialize) {
        let value = serde_json::to_value(value).expect("a setting is plain data");
        let mut kept = self.kept();
        let before = kept.values.insert(key.to_owned(), value.clone());
        if before.as_ref() != Some(&value) {
            self.write_soon(kept, key);
        }
    }

    /// Forgets `key`.
    pub fn remove(&self, key: &str) {
        let mut kept = self.kept();
        if kept.values.remove(key).is_some() {
            self.write_soon(kept, key);
        }
    }

    fn kept(&self) -> MutexGuard<'_, Kept> {
        self.0.kept.lock().unwrap_or_else(PoisonError::into_inner)
    }
}
