/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:38:05.584433
+ Revised: 	2026/12/28 05:36:13.497659
*/

//! The store: a small JSON file, read once and written whole.

use std::collections::BTreeMap;
use std::fs::{self, File};
use std::io::{self, Write};
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};
use std::time::Duration;

use renar_platform_vault::settle;
use serde::Serialize;
use serde::de::DeserializeOwned;
use serde_json::Value;

use crate::data_folder;
use crate::flet::Old;

const FILE: &str = "settings.json";
/// A copy of a file whose text couldn't be understood, for its owner to recover by hand.
const DAMAGED: &str = "settings.damaged.json";
const RETRIES: u32 = 3;
const PAUSE: Duration = Duration::from_millis(50);

/// How often taking over the Flet app's session was tried, from the first failure until it works or isn't wanted.
const TRIES: &str = "renar.old_session_tries";
/// After so many, on as many starts, it isn't tried again.
const MOST_TRIES: u32 = 3;

type Values = BTreeMap<String, Value>;

#[derive(Default)]
struct Kept {
    values: Values,
    /// The file doesn't have them all yet.
    changed: bool,
}

/// What the app remembers on this device. Cheap to clone.
#[derive(Clone, Default)]
pub struct Settings(Arc<Inner>);

#[derive(Default)]
struct Inner {
    kept: Mutex<Kept>,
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
    /// what says it was done. Its session goes first, so a start cut short takes both again and never only one. When
    /// the settings are there and the system doesn't give them, nothing is written or deleted: the next start tries
    /// again. So it does with a session that couldn't be taken, [`MOST_TRIES`] times in all.
    pub(crate) fn taking_over(folder: &Path, old: &Old) -> Self {
        let file = folder.join(FILE);
        let found = read(&file).and_then(|own| match own {
            Some(values) => Ok((values, false)),
            None => Ok(match old.settings()? {
                Some(values) => (values, true),
                None => (Values::default(), old.has_session()),
            }),
        });
        let (values, changed) = match found {
            Ok(found) => found,
            Err(error) => {
                // writing now would replace what can perhaps be read the next time
                tracing::error!(%error, "the settings can't be read: changes last until the app closes");
                return Self::default();
            }
        };
        let settings = Self(Arc::new(Inner {
            kept: Mutex::new(Kept { values, changed }),
            file: Mutex::new(Some(file)),
        }));
        if changed {
            settings.take_over_first(old);
        } else {
            settings.go_on_taking_over(old);
        }
        settings
    }

    fn take_over_first(&self, old: &Old) {
        if !old.hand_over_session() {
            self.kept().values.insert(TRIES.to_owned(), 1.into());
        }
        if self.write().is_ok() {
            old.remove_leftovers();
        }
    }

    /// Tries again to take over a session that couldn't be. Once that is given up, or had nothing to take, what is left
    /// of it goes as soon as the app has a session of its own.
    fn go_on_taking_over(&self, old: &Old) {
        let tries = match self.get(TRIES) {
            Some(tries) => tries,
            None if old.has_session() => MOST_TRIES,
            None => return,
        };
        let done = if tries < MOST_TRIES {
            // counted first: one that ends the app isn't tried forever
            self.set(TRIES, &(tries + 1));
            self.flush();
            old.hand_over_session()
        } else {
            old.forget_session()
        };
        if done {
            self.remove(TRIES);
        }
    }

    /// Somebody signed in: the Flet app's session isn't taken over any more, or signing out would bring it back.
    pub fn note_sign_in(&self) {
        if self.get(TRIES).is_some_and(|tries: u32| tries < MOST_TRIES) {
            self.set(TRIES, &MOST_TRIES);
        }
    }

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
            self.write_soon(kept);
        }
    }

    /// Forgets `key`.
    pub fn remove(&self, key: &str) {
        let mut kept = self.kept();
        if kept.values.remove(key).is_some() {
            self.write_soon(kept);
        }
    }

    /// Has every change in the file before it returns, unless that fails (logged), and every secret in the system's
    /// store. Call it before the app ends: what is written in the background ends with it.
    pub fn flush(&self) {
        drop(self.write());
        settle();
    }

    fn kept(&self) -> MutexGuard<'_, Kept> {
        self.0.kept.lock().unwrap_or_else(PoisonError::into_inner)
    }

    fn write_soon(&self, mut kept: MutexGuard<'_, Kept>) {
        kept.changed = true;
        drop(kept);
        let settings = self.clone();
        std::thread::spawn(move || settings.write());
    }

    /// Writes the values as they are now, unless the file has them: the last writer leaves the newest ones whatever the
    /// order. One already writing is waited for.
    fn write(&self) -> io::Result<()> {
        let file = self.0.file.lock().unwrap_or_else(PoisonError::into_inner);
        let Some(file) = file.as_ref() else {
            return Ok(());
        };
        let text = {
            let mut kept = self.kept();
            if !kept.changed {
                return Ok(());
            }
            kept.changed = false;
            serde_json::to_vec_pretty(&kept.values)?
        };
        replace(file, &text).inspect_err(|error| {
            self.kept().changed = true;
            tracing::error!(%error, "the settings couldn't be saved");
        })
    }
}

/// The values in `file`, or `None` when there is no file. One whose text is damaged counts as empty, once a copy of it is
/// kept.
///
/// # Errors
/// When the file is there and the system doesn't give it, or a damaged one can't be copied.
fn read(file: &Path) -> io::Result<Option<Values>> {
    let Some(text) = contents(file)? else {
        return Ok(None);
    };
    let values = match serde_json::from_slice(&text) {
        Ok(values) => values,
        Err(error) => {
            tracing::error!(%error, "the settings are damaged; starting without them");
            keep_damaged(file)?;
            Values::default()
        }
    };
    Ok(Some(values))
}

/// Copies `file` beside itself. A copy that is there already stays: the first one had what the reader chose, a later one
/// only what came after it was lost.
fn keep_damaged(file: &Path) -> io::Result<()> {
    let copy = file.with_file_name(DAMAGED);
    if !copy.try_exists()? {
        fs::copy(file, copy)?;
    }
    Ok(())
}

/// What `file` holds, or `None` when there is none.
///
/// # Errors
/// When it is there and the system doesn't give it, after a few tries: an antivirus may hold it for a moment.
pub(crate) fn contents(file: &Path) -> io::Result<Option<Vec<u8>>> {
    let mut tries = 0;
    loop {
        match fs::read(file) {
            Ok(text) => return Ok(Some(text)),
            Err(error) if error.kind() == io::ErrorKind::NotFound => return Ok(None),
            Err(error) if tries == RETRIES => return Err(error),
            Err(_) => tries += 1,
        }
        std::thread::sleep(PAUSE);
    }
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
    use super::{DAMAGED, FILE, Settings};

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
    fn a_damaged_file_starts_empty_and_is_replaced_and_its_first_copy_stays() {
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
        let copy = || std::fs::read_to_string(folder.path().join(DAMAGED)).expect("a copy");
        assert_eq!(copy(), "{\"half");
        std::fs::write(folder.path().join(FILE), "again").expect("written");
        drop(Settings::at(folder.path()));
        assert_eq!(copy(), "{\"half");
    }

    #[test]
    fn a_flush_leaves_every_change_in_the_file_and_makes_none_without_any() {
        let folder = tempfile::tempdir().expect("a folder");
        let settings = Settings::at(folder.path());
        settings.flush();
        assert!(!folder.path().join(FILE).exists());
        for number in 0..20 {
            settings.set("number", &number);
            settings.flush();
            let text = std::fs::read_to_string(folder.path().join(FILE)).expect("written");
            assert!(text.contains(&format!("\"number\": {number}")), "{text}");
        }
    }

    #[test]
    fn a_change_that_could_not_be_saved_is_saved_by_the_next_try() {
        let folder = tempfile::tempdir().expect("a folder");
        let settings = Settings::at(folder.path());
        let in_the_way = folder.path().join("settings.new");
        std::fs::create_dir(&in_the_way).expect("a folder where the file is written first");
        settings.set("renar.theme", &"nord");
        assert!(settings.write().is_err());
        std::fs::remove_dir(&in_the_way).expect("gone");
        settings.flush();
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
