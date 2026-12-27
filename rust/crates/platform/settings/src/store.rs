/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:38:05.584433
+ Revised: 	2026/12/27 20:18:02.210794
*/

//! The store: a small JSON file, read once and written whole.

use std::collections::BTreeMap;
use std::fs::{self, File};
use std::io::{self, Write};
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};
use std::time::Duration;

use serde::Serialize;
use serde::de::DeserializeOwned;
use serde_json::Value;

use crate::data_folder;
use crate::flet::Old;

const FILE: &str = "settings.json";
const RETRIES: u32 = 3;
const PAUSE: Duration = Duration::from_millis(50);

type Values = BTreeMap<String, Value>;

/// What the app remembers on this device. Cheap to clone.
#[derive(Clone, Default)]
pub struct Settings(Arc<Inner>);

#[derive(Default)]
struct Inner {
    values: Mutex<Values>,
    /// Held while the file is written, so two changes never mix.
    file: Mutex<Option<PathBuf>>,
}

impl PartialEq for Settings {
    fn eq(&self, other: &Self) -> bool {
        Arc::ptr_eq(&self.0, &other.0)
    }
}

impl Settings {
    /// The settings of this device. Without a folder to keep them in, they last until the app closes.
    #[must_use]
    pub fn open() -> Self {
        data_folder().map_or_else(Self::default, |folder| {
            Self::taking_over(&folder, &Old::on_this_device(&folder))
        })
    }

    /// The settings kept in `folder`.
    #[must_use]
    pub fn at(folder: &Path) -> Self {
        Self::taking_over(folder, &Old::beside(folder))
    }

    /// The settings kept in `folder`; without any, what the Flet app left as `old`, once: the file written here is
    /// what says it was done. Its session goes first, so a start cut short takes both again and never only one.
    pub(crate) fn taking_over(folder: &Path, old: &Old) -> Self {
        let file = folder.join(FILE);
        let found = match read(&file) {
            Ok(found) => found,
            Err(error) => {
                // writing now would replace what can perhaps be read the next time
                tracing::error!(%error, "the settings can't be read: changes last until the app closes");
                return Self::default();
            }
        };
        let (values, taken_over) = match found {
            Some(values) => (values, false),
            None => old.settings().map_or_else(
                || (Values::default(), old.has_session()),
                |values| (values, true),
            ),
        };
        let settings = Self(Arc::new(Inner {
            values: Mutex::new(values),
            file: Mutex::new(Some(file)),
        }));
        if taken_over {
            old.hand_over_session();
            if settings.write().is_ok() {
                old.remove_leftovers();
            }
        }
        settings
    }

    /// The value of `key`, or `None` when there is none or it isn't a `T`.
    #[must_use]
    pub fn get<T: DeserializeOwned>(&self, key: &str) -> Option<T> {
        let value = self.values().get(key)?.clone();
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
        let before = self.values().insert(key.to_owned(), value.clone());
        if before.as_ref() != Some(&value) {
            self.write_soon();
        }
    }

    /// Forgets `key`.
    pub fn remove(&self, key: &str) {
        if self.values().remove(key).is_some() {
            self.write_soon();
        }
    }

    fn values(&self) -> MutexGuard<'_, Values> {
        self.0.values.lock().unwrap_or_else(PoisonError::into_inner)
    }

    fn write_soon(&self) {
        let settings = self.clone();
        std::thread::spawn(move || settings.write());
    }

    /// Writes the values as they are now, so the last writer leaves the newest ones whatever the order.
    fn write(&self) -> io::Result<()> {
        let file = self.0.file.lock().unwrap_or_else(PoisonError::into_inner);
        let Some(file) = file.as_ref() else {
            return Ok(());
        };
        let text = serde_json::to_vec_pretty(&*self.values())?;
        replace(file, &text)
            .inspect_err(|error| tracing::error!(%error, "the settings couldn't be saved"))
    }
}

/// The values in `file`, or `None` when there is no file. One whose text is damaged counts as empty.
///
/// # Errors
/// When the file is there and the system doesn't give it, after a few tries: an antivirus may hold it for a moment.
fn read(file: &Path) -> io::Result<Option<Values>> {
    let mut tries = 0;
    let text = loop {
        match fs::read(file) {
            Ok(text) => break text,
            Err(error) if error.kind() == io::ErrorKind::NotFound => return Ok(None),
            Err(error) if tries == RETRIES => return Err(error),
            Err(_) => tries += 1,
        }
        std::thread::sleep(PAUSE);
    };
    let values = serde_json::from_slice(&text).unwrap_or_else(|error| {
        tracing::error!(%error, "the settings are damaged; starting without them");
        Values::default()
    });
    Ok(Some(values))
}

/// Puts `text` in `file` in one step: a phone that dies half way keeps the old file.
fn replace(file: &Path, text: &[u8]) -> io::Result<()> {
    if let Some(folder) = file.parent() {
        fs::create_dir_all(folder)?;
    }
    let half = file.with_extension("new");
    let mut writing = File::create(&half)?;
    writing.write_all(text)?;
    writing.sync_all()?;
    fs::rename(half, file)
}

#[cfg(test)]
mod tests {
    use super::{FILE, Settings};

    #[test]
    fn what_is_set_is_there_after_a_restart() {
        let folder = tempfile::tempdir().expect("a folder");
        let settings = Settings::at(folder.path());
        settings.set("renar.theme", &"nord");
        settings.set("renar.lang", &"gl");
        settings.remove("renar.lang");
        settings.write().expect("written");
        let again = Settings::at(folder.path());
        assert_eq!(again.get("renar.theme"), Some("nord".to_owned()));
        assert_eq!(again.get::<String>("renar.lang"), None);
        assert_eq!(again.get::<u32>("renar.theme"), None);
    }

    #[test]
    fn a_damaged_file_starts_empty_and_is_replaced() {
        let folder = tempfile::tempdir().expect("a folder");
        std::fs::write(folder.path().join(FILE), "{\"half").expect("written");
        let settings = Settings::at(folder.path());
        assert_eq!(settings.get::<String>("renar.theme"), None);
        settings.set("renar.theme", &"nord");
        settings.write().expect("written");
        assert_eq!(
            Settings::at(folder.path()).get("renar.theme"),
            Some("nord".to_owned())
        );
    }

    #[test]
    fn what_the_system_does_not_give_is_never_written_over() {
        let folder = tempfile::tempdir().expect("a folder");
        let in_the_way = folder.path().join(FILE);
        std::fs::create_dir(&in_the_way).expect("a folder, which can't be read as a file");
        let settings = Settings::at(folder.path());
        settings.set("renar.theme", &"nord");
        settings.write().expect("nothing is written");
        assert_eq!(settings.get("renar.theme"), Some("nord".to_owned()));
        assert!(in_the_way.is_dir());
        assert!(!in_the_way.with_extension("new").exists());
    }

    #[test]
    fn many_changes_at_once_leave_the_newest_values() {
        let folder = tempfile::tempdir().expect("a folder");
        let settings = Settings::at(folder.path());
        for number in 0..50 {
            settings.set("number", &number);
        }
        settings.write().expect("written");
        assert_eq!(Settings::at(folder.path()).get("number"), Some(49));
    }
}
