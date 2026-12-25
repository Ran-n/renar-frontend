/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:08.369113
+ Revised: 	2026/12/26 00:30:49.424391
*/

//! The box every new account ticks: old enough, and the terms and the privacy policy accepted. It starts unticked each
//! time, and the server refuses an account without it.

use dioxus::prelude::*;
use renar_model_i18n::Lang;
use renar_ui_shared::use_words;

const SITE: &str = "https://renar.app/";

/// The page `name` of the site, in the language when it is translated into it.
fn page(name: &str, lang: Lang) -> String {
    match lang {
        Lang::Spanish => format!("{SITE}{}/{name}/", lang.tag()),
        _ => format!("{SITE}{name}/"),
    }
}

/// The sentence cut around its two links, which each language puts where its grammar needs them.
fn pieces(sentence: &str) -> Vec<&str> {
    let mut pieces = Vec::new();
    let mut rest = sentence;
    while let Some(start) = rest.find('{') {
        let Some(length) = rest[start..].find('}') else {
            break;
        };
        pieces.push(&rest[..start]);
        pieces.push(&rest[start..=start + length]);
        rest = &rest[start + length + 1..];
    }
    pieces.push(rest);
    pieces
}

/// The box and its sentence.
#[component]
pub fn Consent(ticked: Signal<bool>, disabled: bool) -> Element {
    let words = use_words();
    let mut ticked = ticked;
    let lang = words.lang();
    let sentence = words.tr("I'm 14 or older and I accept the {terms} and the {privacy}");
    rsx! {
        label { class: "consent",
            input { r#type: "checkbox", checked: ticked(), disabled, onchange: move |event| ticked.set(event.checked()) }
            span {
                for piece in pieces(sentence) {
                    match piece {
                        "{terms}" => rsx! { a { href: page("terms", lang), {words.tr("Terms of Service")} } },
                        "{privacy}" => rsx! { a { href: page("privacy", lang), {words.tr("Privacy Policy")} } },
                        text => rsx! { {text} },
                    }
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_model_i18n::Lang;

    use super::{page, pieces};

    #[test]
    fn every_language_keeps_both_links() {
        let sentence = "I'm 14 or older and I accept the {terms} and the {privacy}";
        for lang in Lang::ALL {
            let pieces = pieces(lang.tr(sentence));
            assert!(
                pieces.contains(&"{terms}") && pieces.contains(&"{privacy}"),
                "{pieces:?}"
            );
            assert_eq!(pieces.concat(), lang.tr(sentence));
        }
    }

    #[test]
    fn the_legal_pages_open_in_the_languages_they_have() {
        assert_eq!(page("terms", Lang::Spanish), "https://renar.app/es/terms/");
        assert_eq!(
            page("privacy", Lang::Galician),
            "https://renar.app/privacy/"
        );
        assert_eq!(page("terms", Lang::Brazilian), "https://renar.app/terms/");
    }
}
