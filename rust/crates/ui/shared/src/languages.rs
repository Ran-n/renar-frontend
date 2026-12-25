/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:11.440158
+ Revised: 	2026/12/25 02:17:11.440158
*/

//! Picking the app's language.

use dioxus::prelude::*;
use renar_model_i18n::Lang;

use crate::flags::flag;
use crate::{Dialog, Icon, Symbol, use_words};

/// The flag of `lang`.
#[component]
pub fn Flag(lang: Lang) -> Element {
    rsx! { img { class: "flag", src: flag(lang), alt: "" } }
}

/// The languages, each under its own name; a press on one hands it to `onpick`.
#[component]
pub fn PickLanguage(onpick: EventHandler<Lang>, onclose: EventHandler) -> Element {
    let words = use_words();
    rsx! {
        Dialog {
            title: words.tr("Language"), onclose,
            actions: rsx! {
                button { class: "text", r#type: "button", onclick: move |_| onclose.call(()), {words.tr("Close")} }
            },
            div { class: "options",
                for lang in Lang::ALL {
                    button {
                        key: "{lang.code()}", r#type: "button", lang: lang.code(), aria_pressed: lang == words.lang(),
                        onclick: move |_| onpick.call(lang),
                        Flag { lang }
                        span { {lang.native_name()} }
                        if lang == words.lang() {
                            Icon { symbol: Symbol::Tick, size: 18 }
                        }
                    }
                }
            }
        }
    }
}
