/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:15.482631
+ Revised: 	2026/12/25 13:52:15.482631
*/

//! What the Flet app left on Windows: its settings, a JSON file in `%APPDATA%\Breren\Renar`, and its saved session
//! (`secrets`). They are read once and stay where they are, because the old program is a folder its owner unpacked and
//! can still open, and it must find them.

use std::collections::BTreeMap;
use std::fs;
use std::io::ErrorKind;
use std::path::PathBuf;

use serde_json::Value;

#[cfg(windows)]
use super::secrets::{keep_in_the_vault, token};
use super::{OURS, PREFIX};

/// Its settings, in the folder Flutter names after the program's company and product.
const SETTINGS: &str = "shared_preferences.json";

/// Puts a session's token where the app looks for it; the error never holds the token.
type Keep = fn(&str) -> Result<(), String>;

/// The Windows program's own folder, and where its session goes.
pub struct Old {
    folder: PathBuf,
    keep: Keep,
}

impl Old {
    /// The folder of the program installed for this user; `None` where there never was one.
    pub fn installed() -> Option<Self> {
        Some(Self {
            folder: folder()?,
            keep: keep_in_the_vault,
        })
    }

    /// Its settings, or `None` when it was never here.
    pub fn settings(&self) -> Option<BTreeMap<String, Value>> {
        let text = match fs::read_to_string(self.folder.join(SETTINGS)) {
            Ok(text) => text,
            Err(error) if error.kind() == ErrorKind::NotFound => return None,
            Err(error) => {
                tracing::error!(%error, "the old app's settings can't be read");
                return None;
            }
        };
        let values = entries(&text)?;
        tracing::info!(count = values.len(), "took over the old app's settings");
        Some(values)
    }

    /// Its saved session, kept for this app. Without one, or when it can't be read or kept (logged), the reader
    /// signs in again.
    pub fn hand_over_session(&self) {
        let Some(token) = token(&self.folder) else {
            return;
        };
        match (self.keep)(&token) {
            Ok(()) => tracing::info!("took over the old app's session"),
            Err(error) => tracing::error!(%error, "the old app's session couldn't be kept"),
        }
    }
}

/// `%APPDATA%\Breren\Renar`: every version from 0.28.0 kept its files there, and moved an older one's in itself.
#[cfg(windows)]
fn folder() -> Option<PathBuf> {
    Some(dirs::data_dir()?.join("Breren").join("Renar"))
}

/// Only Windows had the program.
#[cfg(not(windows))]
fn folder() -> Option<PathBuf> {
    None
}

/// No other system kept the session in a file.
#[cfg(not(windows))]
fn token(_folder: &std::path::Path) -> Option<String> {
    None
}

/// See [`token`].
#[cfg(not(windows))]
fn keep_in_the_vault(_token: &str) -> Result<(), String> {
    Err("this system never had the old session".to_owned())
}

/// The app's keys in Flutter's own file: one JSON object, each key behind `flutter.`, each value as it was saved.
fn entries(text: &str) -> Option<BTreeMap<String, Value>> {
    let all: BTreeMap<String, Value> = serde_json::from_str(text)
        .inspect_err(|error| tracing::error!(%error, "the old app's settings aren't JSON"))
        .ok()?;
    let ours = all.into_iter().filter_map(|(key, value)| {
        let key = key.strip_prefix(PREFIX)?;
        key.starts_with(OURS).then(|| (key.to_owned(), value))
    });
    Some(ours.collect())
}

#[cfg(test)]
mod tests {
    use std::path::Path;
    use std::sync::Mutex;

    use super::{Old, SETTINGS};
    use crate::Settings;
    use crate::flet;

    const SAVED: &str = r#"{
        "flutter.renar.theme.7": "nord",
        "flutter.renar.library.filter_favorites": true,
        "flutter.renar.social.tab": 2,
        "flutter.renar.custom_themes_list": "[{\"name\":\"Mar & c\u00e9u\"}]",
        "flutter.somebody.else": "x"
    }"#;

    /// What the app was asked to keep, in place of the system's secret store.
    static KEPT: Mutex<Vec<String>> = Mutex::new(Vec::new());

    fn remember(token: &str) {
        KEPT.lock()
            .expect("no test panics holding it")
            .push(token.to_owned());
    }

    fn old_app(folder: &Path) -> flet::Old {
        flet::Old {
            phone: folder.join("new"),
            desktop: Some(Old {
                folder: folder.join("old"),
                keep: |token: &str| {
                    remember(token);
                    Ok(())
                },
            }),
        }
    }

    #[test]
    fn the_windows_app_s_settings_are_taken_over_once_and_stay_for_it() {
        let scratch = tempfile::tempdir().expect("a folder");
        let (new, old) = (scratch.path().join("new"), scratch.path().join("old"));
        std::fs::create_dir_all(&old).expect("made");
        std::fs::write(old.join(SETTINGS), SAVED).expect("written");

        let settings = Settings::taking_over(&new, &old_app(scratch.path()));
        assert_eq!(settings.get("renar.theme.7"), Some("nord".to_owned()));
        assert_eq!(settings.get("renar.library.filter_favorites"), Some(true));
        assert_eq!(settings.get("renar.social.tab"), Some(2));
        assert_eq!(settings.get::<String>("somebody.else"), None);
        let themes: String = settings.get("renar.custom_themes_list").expect("text");
        assert!(themes.contains("Mar & c\u{e9}u"));
        assert!(old.join(SETTINGS).exists(), "the old program still opens");

        // what the old program saves afterwards is its own
        std::fs::write(
            old.join(SETTINGS),
            r#"{"flutter.renar.theme.7": "dracula"}"#,
        )
        .expect("written");
        let again = Settings::taking_over(&new, &old_app(scratch.path()));
        assert_eq!(again.get("renar.theme.7"), Some("nord".to_owned()));
    }

    #[test]
    fn settings_that_are_not_json_are_left_alone() {
        let scratch = tempfile::tempdir().expect("a folder");
        let old = scratch.path().join("old");
        std::fs::create_dir_all(&old).expect("made");
        std::fs::write(old.join(SETTINGS), "{\"half").expect("written");
        let settings = Settings::taking_over(&scratch.path().join("new"), &old_app(scratch.path()));
        assert_eq!(settings.get::<String>("renar.theme.7"), None);
        assert!(!scratch.path().join("new").join("settings.json").exists());
    }

    #[cfg(windows)]
    #[test]
    fn the_windows_app_s_session_is_handed_over_once_with_its_settings() {
        use super::super::secrets::tests::{signed_in, write_secrets};

        let scratch = tempfile::tempdir().expect("a folder");
        let (new, old) = (scratch.path().join("new"), scratch.path().join("old"));
        std::fs::create_dir_all(&old).expect("made");
        std::fs::write(old.join(SETTINGS), SAVED).expect("written");
        write_secrets(&old, &signed_in("made-up-token"));

        drop(Settings::taking_over(&new, &old_app(scratch.path())));
        drop(Settings::taking_over(&new, &old_app(scratch.path())));
        let kept = KEPT.lock().expect("no test panics holding it");
        assert_eq!(*kept, ["made-up-token"], "once, and only the token");
    }
}
