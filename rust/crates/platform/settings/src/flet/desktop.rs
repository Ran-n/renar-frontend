/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:15.482631
+ Revised: 	2026/12/28 05:36:12.921941
*/

//! What the Flet app left on Windows: its settings, a JSON file in `%APPDATA%\Breren\Renar`, and its saved session
//! (`secrets`). They are read once and stay where they are, because the old program is a folder its owner unpacked and
//! can still open, and it must find them.

use std::collections::BTreeMap;
use std::io;
use std::path::PathBuf;

use serde_json::Value;

#[cfg(windows)]
use super::secrets::{keep_in_the_vault, own, token};
use super::{OURS, PREFIX};
use crate::store::contents;

/// Its settings, in the folder Flutter names after the program's company and product.
const SETTINGS: &str = "shared_preferences.json";

/// This app's own session, or why it isn't known.
type Own = fn() -> Result<Option<String>, String>;
/// Puts a session's token where the app looks for it; the error never holds the token.
type Keep = fn(&str) -> Result<(), String>;

/// The Windows program's own folder, and where its session goes.
pub struct Old {
    folder: PathBuf,
    own: Own,
    keep: Keep,
}

impl Old {
    /// The folder of the program installed for this user; `None` where there never was one.
    pub fn installed() -> Option<Self> {
        Some(Self {
            folder: folder()?,
            own,
            keep: keep_in_the_vault,
        })
    }

    /// Its settings, or `None` when it was never here or they aren't JSON.
    ///
    /// # Errors
    /// When they are there and the system doesn't give them.
    pub fn settings(&self) -> io::Result<Option<BTreeMap<String, Value>>> {
        let text = contents(&self.folder.join(SETTINGS))?;
        let values = text.and_then(|text| entries(&text));
        if let Some(values) = &values {
            tracing::info!(count = values.len(), "took over the old app's settings");
        }
        Ok(values)
    }

    /// Its saved session, kept for this app unless it has one. Answers whether nothing is left to try: `false` when it
    /// couldn't be read or kept (logged), and the reader signs in meanwhile.
    pub fn hand_over_session(&self) -> bool {
        self.take()
            .inspect_err(
                |error| tracing::error!(%error, "the old app's session couldn't be taken over"),
            )
            .is_ok()
    }

    fn take(&self) -> Result<(), String> {
        let Some(token) = token(&self.folder)? else {
            return Ok(());
        };
        if (self.own)()?.is_some() {
            tracing::info!("the app has a session of its own; the old app's isn't needed");
            return Ok(());
        }
        (self.keep)(&token)?;
        tracing::info!("took over the old app's session");
        Ok(())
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
#[expect(clippy::unnecessary_wraps, reason = "the shape is the Windows one's")]
fn token(_folder: &std::path::Path) -> Result<Option<String>, String> {
    Ok(None)
}

/// See [`token`].
#[cfg(not(windows))]
#[expect(clippy::unnecessary_wraps, reason = "the shape is the Windows one's")]
fn own() -> Result<Option<String>, String> {
    Ok(None)
}

/// See [`token`].
#[cfg(not(windows))]
fn keep_in_the_vault(_token: &str) -> Result<(), String> {
    Err("this system never had the old session".to_owned())
}

/// The app's keys in Flutter's own file: one JSON object, each key behind `flutter.`, each value as it was saved.
fn entries(text: &[u8]) -> Option<BTreeMap<String, Value>> {
    let all: BTreeMap<String, Value> = serde_json::from_slice(text)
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
    #[cfg(windows)]
    use std::cell::Cell;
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
                own: || Ok(None),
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

    #[cfg(windows)]
    thread_local! {
        /// How often the store was asked to keep the session, and how often it refuses first.
        static ASKED: Cell<u32> = const { Cell::new(0) };
        static REFUSALS: Cell<u32> = const { Cell::new(0) };
        /// Whether the app has a session of its own.
        static SIGNED_IN: Cell<bool> = const { Cell::new(false) };
    }

    /// Starts the app `starts` times over an old session the store refuses `refusals` times, with `between` done at the
    /// end of the first. Answers how often the store was asked in all.
    #[cfg(windows)]
    fn asked_for(refusals: u32, starts: u32, between: fn(&Settings)) -> u32 {
        use super::super::secrets::tests::{signed_in, write_secrets};

        let scratch = tempfile::tempdir().expect("a folder");
        let old = scratch.path().join("old");
        std::fs::create_dir_all(&old).expect("made");
        std::fs::write(old.join(SETTINGS), SAVED).expect("written");
        write_secrets(&old, &signed_in("made-up-token"));
        ASKED.set(0);
        REFUSALS.set(refusals);
        SIGNED_IN.set(false);
        for start in 0..starts {
            let mut app = old_app(scratch.path());
            app.desktop = Some(Old {
                folder: old.clone(),
                own: || Ok(SIGNED_IN.get().then(|| "own".to_owned())),
                keep: |_| {
                    ASKED.set(ASKED.get() + 1);
                    let refused = ASKED.get() <= REFUSALS.get();
                    (!refused).then_some(()).ok_or_else(|| "busy".to_owned())
                },
            });
            let settings = Settings::taking_over(&scratch.path().join("new"), &app);
            assert_eq!(settings.get("renar.theme.7"), Some("nord".to_owned()));
            if start == 0 {
                between(&settings);
            }
            settings.flush();
        }
        ASKED.get()
    }

    #[cfg(windows)]
    #[test]
    fn a_session_that_could_not_be_kept_is_tried_again_on_three_starts_in_all() {
        assert_eq!(asked_for(1, 5, |_| ()), 2, "the second start took it");
        assert_eq!(asked_for(9, 6, |_| ()), 3);
    }

    #[cfg(windows)]
    #[test]
    fn a_session_is_not_brought_back_once_somebody_signed_in() {
        assert_eq!(asked_for(1, 4, Settings::note_sign_in), 1, "and out again");
        assert_eq!(asked_for(1, 4, |_| SIGNED_IN.set(true)), 1);
    }
}
