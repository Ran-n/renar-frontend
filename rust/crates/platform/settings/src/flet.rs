/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:38:05.403666
+ Revised: 	2026/12/28 05:36:12.809415
*/

//! What the Flet app left on the device: Android updates it in place, so its files are still there. On Windows it
//! kept them in a folder of its own, which still is the old program's (`desktop`).

mod desktop;
#[cfg(target_os = "android")]
mod keystore;
mod phone;
#[cfg(windows)]
mod secrets;
mod xml;

use std::collections::BTreeMap;
use std::fs;
use std::io::{self, ErrorKind};
use std::path::{Path, PathBuf};

use renar_platform_vault::is_trial;
use serde_json::Value;

use crate::store::contents;
use xml::{attribute, plain};

/// Its settings, next to the app's own files.
const SETTINGS: &str = "../shared_prefs/FlutterSharedPreferences.xml";
/// Where Android keeps an app's own settings, next to its files. Only a phone's copy of the old app made one.
const PREFERENCES: &str = "../shared_prefs";
/// The rest of what it left on a phone: the Python app it unpacked (35 MB), the colours of its start screen, a folder
/// Flutter made, and its pictures, downloaded updates and log, which Android only clears when it runs out of room.
const LEFTOVERS: [&str; 6] = [
    "flet",
    "data",
    "../app_flutter",
    "../cache/posters",
    "../cache/updates",
    "../cache/console.log",
];
/// The certificates it unpacked at each start were `tmp<random>cacert.pem` here.
const CACHE: &str = "../cache";
/// Flutter puts this before each key.
const PREFIX: &str = "flutter.";
/// The app's own keys all start like this; the rest are Flet's.
const OURS: &str = "renar.";

/// What it left, wherever this device has it.
pub struct Old {
    /// The app's own folder, the Android app's too.
    phone: PathBuf,
    /// The Windows app's folder; only the installed app looks there.
    desktop: Option<desktop::Old>,
}

impl Old {
    /// Only what lies beside `folder`, as on Android.
    pub fn beside(folder: &Path) -> Self {
        let (phone, desktop) = (folder.to_owned(), None);
        Self { phone, desktop }
    }

    /// What lies beside `folder`, and on Windows the old program's own folder. That one holds a real session, which a
    /// copy built for a trial leaves alone.
    pub fn on_this_device(folder: &Path) -> Self {
        let old = (!is_trial()).then(desktop::Old::installed).flatten();
        let (phone, desktop) = (folder.to_owned(), old);
        Self { phone, desktop }
    }

    /// Its settings, or `None` when it was never here.
    ///
    /// # Errors
    /// When they are there and the system doesn't give them.
    pub fn settings(&self) -> io::Result<Option<BTreeMap<String, Value>>> {
        match (settings(&self.phone)?, &self.desktop) {
            (None, Some(desktop)) => desktop.settings(),
            (found, _) => Ok(found),
        }
    }

    /// Whether it left a phone's session, which it could have done without any settings.
    pub fn has_session(&self) -> bool {
        phone::has_session(&self.phone)
    }

    /// Its saved session goes to the app's own secret store, unless that has one. Answers whether nothing is left to
    /// try: also when there was no session.
    pub fn hand_over_session(&self) -> bool {
        let phone = phone::hand_over(&self.phone, &phone::ThisPhone);
        let desktop = self.desktop.as_ref();
        phone && desktop.is_none_or(desktop::Old::hand_over_session)
    }

    /// Deletes a phone's session that won't be taken over, once this app has its own. Answers whether none is left.
    pub fn forget_session(&self) -> bool {
        phone::forget(&self.phone, &phone::ThisPhone)
    }

    /// Deletes what nothing reads any more. The Windows program's files stay: it can still be opened.
    pub fn remove_leftovers(&self) {
        remove_leftovers(&self.phone);
    }
}

/// Its settings, or `None` when it was never here.
fn settings(folder: &Path) -> io::Result<Option<BTreeMap<String, Value>>> {
    let Some(text) = contents(&folder.join(SETTINGS))? else {
        return Ok(None);
    };
    let values = entries(&String::from_utf8_lossy(&text));
    tracing::info!(count = values.len(), "took over the old app's settings");
    Ok(Some(values))
}

/// Deletes what nothing reads any more. Without Android's folder of settings beside `folder` this is no phone, and the
/// folders around it are other programs'.
fn remove_leftovers(folder: &Path) {
    if !folder.join(PREFERENCES).is_dir() {
        return;
    }
    let named = LEFTOVERS.iter().map(|name| folder.join(name));
    for path in named.chain(certificates(&folder.join(CACHE))) {
        remove(&path);
    }
    remove(&folder.join(SETTINGS));
}

/// The lists of certificates left in `cache`.
fn certificates(cache: &Path) -> Vec<PathBuf> {
    let Ok(files) = fs::read_dir(cache) else {
        return Vec::new();
    };
    files
        .filter_map(|file| Some(file.ok()?.path()))
        .filter(|path| {
            let name = path.file_name().unwrap_or_default().to_string_lossy();
            name.starts_with("tmp") && name.ends_with("cacert.pem")
        })
        .collect()
}

/// Deletes a file or a folder that may not be there.
fn remove(path: &Path) {
    let removed = if path.is_dir() {
        fs::remove_dir_all(path)
    } else {
        fs::remove_file(path)
    };
    if let Err(error) = removed
        && error.kind() != ErrorKind::NotFound
    {
        let name = path.file_name().unwrap_or_default().to_string_lossy();
        tracing::warn!(%error, %name, "something of the old app's couldn't be deleted");
    }
}

/// The app's keys in Android's own format: `<string name="key">text</string>`, `<boolean name="key" value="true" />`.
fn entries(text: &str) -> BTreeMap<String, Value> {
    text.split('<')
        .filter_map(|tag| {
            let (tag, inside) = tag.split_once('>')?;
            let key = attribute(tag, "name")?;
            let key = key.strip_prefix(PREFIX)?;
            if !key.starts_with(OURS) {
                return None;
            }
            let value = if tag.starts_with("string ") {
                Value::String(plain(inside))
            } else {
                serde_json::from_str(&attribute(tag, "value")?).ok()?
            };
            Some((key.to_owned(), value))
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use std::fs;

    use serde_json::json;

    use super::remove_leftovers;
    use crate::Settings;

    const OLD: &str = r#"<?xml version='1.0' encoding='utf-8' standalone='yes' ?>
<map>
    <string name="flutter.renar.theme.7">nord</string>
    <string name="flutter.renar.lang">pt</string>
    <string name="flutter.renar.custom_themes_list">[{&quot;name&quot;:&quot;Mar &amp; c&#233;u&quot;}]</string>
    <boolean name="flutter.renar.library.filter_favorites" value="true" />
    <long name="flutter.renar.social.tab" value="2" />
    <string name="flutter.somebody.else">x</string>
</map>"#;

    #[test]
    fn the_old_app_s_settings_are_taken_over_once_and_its_files_go() {
        let app = tempfile::tempdir().expect("a folder");
        let (files, prefs) = (app.path().join("files"), app.path().join("shared_prefs"));
        std::fs::create_dir_all(files.join("flet/app")).expect("made");
        std::fs::create_dir(&prefs).expect("made");
        let old = prefs.join("FlutterSharedPreferences.xml");
        std::fs::write(&old, OLD).expect("written");

        let settings = Settings::at(&files);
        assert_eq!(settings.get("renar.theme.7"), Some("nord".to_owned()));
        assert_eq!(settings.get("renar.lang"), Some("pt".to_owned()));
        assert_eq!(settings.get("renar.library.filter_favorites"), Some(true));
        assert_eq!(settings.get("renar.social.tab"), Some(2));
        assert_eq!(settings.get::<String>("somebody.else"), None);
        let themes: String = settings.get("renar.custom_themes_list").expect("text");
        let themes: serde_json::Value = serde_json::from_str(&themes).expect("JSON");
        assert_eq!(themes, json!([{"name": "Mar & céu"}]));

        assert!(!old.exists());
        assert!(!files.join("flet").exists());
        let again = Settings::at(&files);
        assert_eq!(again.get("renar.theme.7"), Some("nord".to_owned()));
    }

    #[test]
    fn old_settings_the_system_does_not_give_wait_for_another_start() {
        let app = tempfile::tempdir().expect("a folder");
        let (files, prefs) = (app.path().join("files"), app.path().join("shared_prefs"));
        let old = prefs.join("FlutterSharedPreferences.xml");
        fs::create_dir_all(files.join("flet")).expect("made");
        fs::create_dir_all(&old).expect("a folder, which can't be read as a file");
        let settings = Settings::at(&files);
        settings.set("renar.lang", &"gl");
        settings.flush();
        assert_eq!(settings.get("renar.lang"), Some("gl".to_owned()));
        assert!(old.exists() && files.join("flet").exists());
        assert!(!files.join("settings.json").exists());

        fs::remove_dir(&old).expect("gone");
        fs::write(&old, OLD).expect("written");
        let again = Settings::at(&files);
        assert_eq!(again.get("renar.theme.7"), Some("nord".to_owned()));
        assert!(!old.exists());
    }

    #[test]
    fn what_the_old_app_kept_in_its_cache_goes_and_the_rest_stays() {
        let app = tempfile::tempdir().expect("a folder");
        for folder in [
            "files/data",
            "shared_prefs",
            "cache/posters",
            "cache/updates",
            "cache/pictures",
        ] {
            fs::create_dir_all(app.path().join(folder)).expect("made");
        }
        for file in [
            "posters/a.jpg",
            "updates/a.apk",
            "tmp1cacert.pem",
            "console.log",
            "pictures/a",
        ] {
            fs::write(app.path().join("cache").join(file), b"1").expect("written");
        }
        remove_leftovers(&app.path().join("files"));
        let names = |folder: &str| -> Vec<_> {
            let files = fs::read_dir(app.path().join(folder)).expect("listed");
            files.map(|file| file.expect("read").file_name()).collect()
        };
        assert_eq!(names("cache"), ["pictures"]);
        assert_eq!(names("cache/pictures"), ["a"]);
        assert!(names("files").is_empty());
    }

    #[test]
    fn a_computer_s_other_folders_are_left_alone() {
        let programs = tempfile::tempdir().expect("a folder");
        let [ours, theirs] = ["Renar", "cache/updates"].map(|name| programs.path().join(name));
        fs::create_dir_all(&ours).expect("made");
        fs::create_dir_all(&theirs).expect("made");
        remove_leftovers(&ours);
        assert!(theirs.is_dir());
    }
}
