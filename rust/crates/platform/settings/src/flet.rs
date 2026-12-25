/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:38:05.403666
+ Revised: 	2026/12/24 23:38:05.403666
*/

//! What the Flet app left on the device: Android updates it in place, so its files are still there.

use std::collections::BTreeMap;
use std::fs;
use std::io::ErrorKind;
use std::path::Path;

use serde_json::Value;

/// Its settings, next to the app's own files.
const SETTINGS: &str = "../shared_prefs/FlutterSharedPreferences.xml";
/// The Python app it unpacked, 35 MB.
const PROGRAM: &str = "flet";
/// Flutter puts this before each key.
const PREFIX: &str = "flutter.";
/// The app's own keys all start like this; the rest are Flet's.
const OURS: &str = "renar.";

/// Its settings, or `None` when it was never here.
pub fn settings(folder: &Path) -> Option<BTreeMap<String, Value>> {
    let text = match fs::read_to_string(folder.join(SETTINGS)) {
        Ok(text) => text,
        Err(error) if error.kind() == ErrorKind::NotFound => return None,
        Err(error) => {
            tracing::error!(%error, "the old app's settings can't be read");
            return None;
        }
    };
    let values = entries(&text);
    tracing::info!(count = values.len(), "took over the old app's settings");
    Some(values)
}

/// Deletes what nothing reads any more.
pub fn remove_leftovers(folder: &Path) {
    let program = folder.join(PROGRAM);
    if program.is_dir()
        && let Err(error) = fs::remove_dir_all(program)
    {
        tracing::warn!(%error, "the old app's files couldn't be deleted");
    }
    let settings = folder.join(SETTINGS);
    if settings.is_file()
        && let Err(error) = fs::remove_file(settings)
    {
        tracing::warn!(%error, "the old app's settings couldn't be deleted");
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

fn attribute(tag: &str, name: &str) -> Option<String> {
    let (_, rest) = tag.split_once(&format!(" {name}=\""))?;
    let (value, _) = rest.split_once('"')?;
    Some(plain(value))
}

/// `text` with its XML escapes undone.
fn plain(text: &str) -> String {
    let mut out = String::with_capacity(text.len());
    let mut rest = text;
    while let Some((before, after)) = rest.split_once('&') {
        out.push_str(before);
        let Some((name, after)) = after.split_once(';') else {
            out.push('&');
            rest = after;
            continue;
        };
        match name {
            "lt" => out.push('<'),
            "gt" => out.push('>'),
            "quot" => out.push('"'),
            "apos" => out.push('\''),
            "amp" => out.push('&'),
            code => out.extend(numbered(code)),
        }
        rest = after;
    }
    out.push_str(rest);
    out
}

/// The letter of `#10` or `#xA`.
fn numbered(code: &str) -> Option<char> {
    let digits = code.strip_prefix('#')?;
    let number = match digits.strip_prefix('x') {
        Some(hex) => u32::from_str_radix(hex, 16),
        None => digits.parse(),
    };
    char::from_u32(number.ok()?)
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use crate::Settings;

    const OLD: &str = r#"<?xml version='1.0' encoding='utf-8' standalone='yes' ?>
<map>
    <string name="flutter.renar.theme.7">nord</string>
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
}
