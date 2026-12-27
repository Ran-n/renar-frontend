/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:32.779197
+ Revised: 	2026/12/27 23:47:02.229861
*/

//! The app's language, which is also the account's.

use dioxus::prelude::*;
use renar_model_i18n::Lang;
use renar_ui_auth::{ended, language_change};
use renar_ui_shared::{
    Account, Change, Changes, Flag, PickLanguage, Symbol, Toasts, Words, pick_language, use_words,
};

use crate::account::save;
use crate::tiles::Tile;

/// Speaks `lang` from now on, and tells the account: the next start takes the account's.
fn speak(lang: Lang, words: Words) {
    let before = words.lang();
    pick_language(lang);
    if lang == before {
        return;
    }
    let saving = save(language_change(lang));
    spawn(async move {
        let error = saving.await.err();
        if error.as_ref().is_some_and(ended) {
            return;
        }
        if let Some(error) = &error {
            tracing::warn!(%error, "the account couldn't be told its language");
        }
        if consume_context::<Account>().awaits_language() {
            return; // another was picked meanwhile: its answer goes on
        }
        if error.is_some() {
            consume_context::<Toasts>().complain(words.tr("Could not save this setting"));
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
        Tile { lead: Symbol::Translate, title: words.tr("Language"), about: lang.native_name(),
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
