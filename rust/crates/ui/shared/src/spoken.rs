/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/26 00:28:41.123769
+ Revised: 	2026/12/26 01:17:11.524641
*/

//! Which language the app speaks: the reader's pick, the account's, and which of the two Portugueses, which only this
//! device knows: the server has one Portuguese for both.

use dioxus::prelude::*;
use renar_model_i18n::Lang;
use renar_platform_settings::Settings;

use crate::Words;

/// Where this device keeps its language, under the Flet app's key.
const LANGUAGE: &str = "renar.lang";
/// The Portuguese the reader picked here, if they ever did.
const PORTUGUESE: &str = "renar.portuguese";

/// The language this device spoke last; English at first.
#[must_use]
pub fn saved_language(settings: &Settings) -> Lang {
    read(settings, LANGUAGE).unwrap_or(Lang::English)
}

fn read(settings: &Settings, key: &str) -> Option<Lang> {
    let tag: Option<String> = settings.get(key);
    tag.and_then(|tag| Lang::from_tag(&tag))
}

/// Speaks `lang`, which the reader picked, from now on.
pub fn pick_language(lang: Lang) {
    let settings = consume_context::<Settings>();
    note_pick(lang, &settings);
    speak(lang, &settings);
}

fn note_pick(lang: Lang, settings: &Settings) {
    if matches!(lang, Lang::Portuguese | Lang::Brazilian) {
        settings.set(PORTUGUESE, &lang.tag());
    }
}

fn speak(lang: Lang, settings: &Settings) {
    settings.set(LANGUAGE, &lang.tag());
    consume_context::<Words>().speak(lang);
}

/// Speaks the account's language, which the server knows by `code`. Answers whether that changed anything.
#[must_use]
pub fn speak_like_the_account(code: &str) -> bool {
    let settings = consume_context::<Settings>();
    let now = consume_context::<Words>().lang();
    let other = of_the_account(code, now, &settings);
    if let Some(lang) = other {
        speak(lang, &settings);
    }
    other.is_some()
}

/// The language to change to from `now` for an account with `code`, or `None` when they are the same to the server.
fn of_the_account(code: &str, now: Lang, settings: &Settings) -> Option<Lang> {
    if code == now.server_code() {
        return None;
    }
    let lang = Lang::from_tag(code)?;
    if lang == Lang::Portuguese {
        return Some(read(settings, PORTUGUESE).unwrap_or(lang));
    }
    Some(lang)
}

/// Turns European Portuguese into the one of the device's region while the reader never picked either.
pub fn use_the_region_s_portuguese() {
    let words = use_context::<Words>();
    use_effect(move || {
        let settings = consume_context::<Settings>();
        if !is_open(words.lang(), &settings) {
            return;
        }
        spawn(async move {
            let own = Lang::portuguese_of(&device_languages().await);
            // the reader may have picked one meanwhile
            if own != Lang::Portuguese && is_open(words.lang(), &settings) {
                speak(own, &settings);
            }
        });
    });
}

/// Marks the page with the language spoken, so a screen reader pronounces it as such.
pub fn use_marked_page() {
    let words = use_context::<Words>();
    use_effect(move || {
        document::eval(&format!(
            "document.documentElement.lang = '{}';",
            words.lang().tag()
        ));
    });
}

/// Whether `lang` is a Portuguese that nobody picked over the other.
fn is_open(lang: Lang, settings: &Settings) -> bool {
    lang == Lang::Portuguese && read(settings, PORTUGUESE).is_none()
}

/// The languages this device is set to, the favourite one first; none when it can't tell.
pub async fn device_languages() -> Vec<String> {
    let languages = document::eval("return Array.from(navigator.languages || []);")
        .join::<Vec<String>>()
        .await;
    languages.unwrap_or_else(|error| {
        tracing::warn!(%error, "the device's languages couldn't be read");
        Vec::new()
    })
}

#[cfg(test)]
mod tests {
    use renar_model_i18n::Lang;
    use renar_platform_settings::Settings;

    use super::{LANGUAGE, PORTUGUESE, is_open, note_pick, of_the_account, saved_language};

    #[test]
    fn a_device_speaks_what_it_saved() {
        let settings = Settings::default();
        assert_eq!(saved_language(&settings), Lang::English);
        for lang in Lang::ALL {
            settings.set(LANGUAGE, &lang.tag());
            assert_eq!(saved_language(&settings), lang);
        }
    }

    #[test]
    fn the_server_s_portuguese_leaves_the_reader_s_alone() {
        let settings = Settings::default();
        for lang in [Lang::Portuguese, Lang::Brazilian] {
            assert_eq!(of_the_account("pt", lang, &settings), None);
        }
        assert_eq!(
            of_the_account("es", Lang::Brazilian, &settings),
            Some(Lang::Spanish)
        );
        assert_eq!(of_the_account("fr", Lang::Brazilian, &settings), None);
    }

    #[test]
    fn an_account_that_turns_portuguese_gets_the_one_picked_here() {
        let settings = Settings::default();
        let account = |settings| of_the_account("pt", Lang::Spanish, settings);
        assert_eq!(account(&settings), Some(Lang::Portuguese));
        note_pick(Lang::Brazilian, &settings);
        note_pick(Lang::Spanish, &settings);
        assert_eq!(account(&settings), Some(Lang::Brazilian));
    }

    #[test]
    fn the_region_decides_only_until_the_reader_picks() {
        let settings = Settings::default();
        settings.set(LANGUAGE, &"pt"); // as an older version left it
        assert!(is_open(saved_language(&settings), &settings));
        assert!(!is_open(Lang::Brazilian, &settings));
        assert!(!is_open(Lang::Galician, &settings));
        note_pick(Lang::Portuguese, &settings);
        assert_eq!(settings.get(PORTUGUESE), Some("pt".to_owned()));
        assert!(!is_open(Lang::Portuguese, &settings));
    }
}
