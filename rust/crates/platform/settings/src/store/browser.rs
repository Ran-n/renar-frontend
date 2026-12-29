/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/29 20:30:03.841139
+ Revised: 	2026/12/29 21:51:38.200499
*/

//! The store in a browser: the whole text of the file a device would have, under one name in the site's storage.

use std::sync::{Arc, Mutex, MutexGuard};

use super::{Inner, Kept, Settings, Values};

const NAME: &str = "renar.settings";

fn storage() -> Option<web_sys::Storage> {
    web_sys::window().and_then(|window| window.local_storage().ok().flatten())
}

/// What the site's storage holds now.
fn stored() -> Option<Values> {
    let text = storage()?.get_item(NAME).ok().flatten()?;
    serde_json::from_str(&text)
        .inspect_err(
            |error| tracing::error!(%error, "the settings are damaged; starting without them"),
        )
        .ok()
}

impl Settings {
    /// The settings of this browser. One that keeps nothing for the site has them until the page is closed.
    #[must_use]
    pub fn open() -> Self {
        Self(Arc::new(Inner {
            kept: Mutex::new(Kept {
                values: stored().unwrap_or_default(),
            }),
        }))
    }

    /// Somebody signed in. A browser has no other app's session to leave behind.
    pub fn note_sign_in(&self) {}

    /// Every change is stored already.
    pub fn flush(&self) {}

    #[expect(
        clippy::unused_self,
        clippy::needless_pass_by_value,
        reason = "the same call as a device's, which writes on a thread of its own"
    )]
    pub(super) fn write_soon(&self, kept: MutexGuard<'_, Kept>, key: &str) {
        // only this one changes: another tab may have changed the rest since this one read them
        let mut values = stored().unwrap_or_else(|| kept.values.clone());
        match kept.values.get(key) {
            Some(value) => values.insert(key.to_owned(), value.clone()),
            None => values.remove(key),
        };
        let saved = serde_json::to_string(&values)
            .ok()
            .and_then(|text| storage().map(|storage| storage.set_item(NAME, &text)));
        if !matches!(saved, Some(Ok(()))) {
            tracing::error!("the settings couldn't be saved");
        }
    }
}
