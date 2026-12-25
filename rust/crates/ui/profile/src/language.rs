/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:32.779197
+ Revised: 	2026/12/25 02:50:32.779197
*/

//! The app's language, which is also the account's.

use dioxus::prelude::*;
use renar_model_api::ProfileUpdate;
use renar_model_i18n::Lang;
use renar_platform_settings::Settings;
use renar_ui_auth::ended;
use renar_ui_shared::{
    Change, Changes, Flag, LANGUAGE, PickLanguage, Symbol, Toasts, Words, use_words,
};

use crate::account::save;
use crate::tiles::Tile;

/// Speaks `lang` from now on, and tells the account: the next start takes the account's.
fn speak(lang: Lang, words: Words) {
    if lang == words.lang() {
        return;
    }
    consume_context::<Settings>().set(LANGUAGE, &lang.code());
    words.speak(lang);
    let change = ProfileUpdate {
        language: Some(lang.code().to_owned()),
        ..ProfileUpdate::default()
    };
    spawn(async move {
        match save(&change).await {
            Ok(_) => {}
            Err(error) if ended(&error) => return,
            Err(error) => {
                tracing::warn!(%error, "the account couldn't be told its language");
                consume_context::<Toasts>().complain(words.tr("Could not save this setting"));
            }
        }
        consume_context::<Changes>().note(Change::Everything); // titles come in the reader's language
    });
}

/// The row that shows and changes it.
#[component]
pub fn LanguageTile() -> Element {
    let words = use_words();
    let lang = words.lang();
    let mut open = use_signal(|| false);
    rsx! {
        Tile { lead: Symbol::Translate, title: words.tr("Language"), about: lang.native_name(), chevron: false,
            onclick: move |()| open.set(true),
            Flag { lang }
        }
        if open() {
            PickLanguage {
                onclose: move |()| open.set(false),
                onpick: move |lang: Lang| {
                    open.set(false);
                    speak(lang, words);
                },
            }
        }
    }
}
