/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:26.583522
+ Revised: 	2026/12/26 00:30:49.348973
*/

//! Where the data comes from, and the legal pages.

use dioxus::prelude::*;
use renar_model_i18n::Lang;
use renar_ui_shared::{Icon, Symbol, use_words};

use crate::parts::{Chapter, Page};

/// TMDB's own mark.
const TMDB: &str = include_str!("art/tmdb.svg");
/// TMDB's terms ask for these very words, so they are never translated.
const TMDB_NOTICE: &str = include_str!("tmdb.txt");
const SITE: &str = "https://renar.app/";

/// The legal page called `name`: in Spanish where it is translated, in English for everybody else.
fn address(name: &str, lang: Lang) -> String {
    match lang {
        Lang::Spanish => format!("{SITE}es/{name}/"),
        _ => format!("{SITE}{name}/"),
    }
}

/// Whose data Renar shows, and what it promises.
#[component]
pub fn LegalScreen() -> Element {
    let words = use_words();
    rsx! {
        Page { title: "Legal",
            Chapter { title: words.tr("Content data"), about: words.tr("Where Renar's film, TV and book data comes from."),
                p { {words.tr("Renar uses The Movie Database (TMDB) to fetch posters, titles, and episode data.")} }
                div { class: "about-source",
                    span { dangerous_inner_html: TMDB }
                    p { lang: "en", {TMDB_NOTICE} }
                }
                p { {words.tr("TheTVDB is used as a fallback when TMDB has no match for a title.")} }
                p { {words.tr("Books, their editions and covers come from Open Library, run by the Internet Archive.")} }
                p { {words.tr("Which films and series are based on which books comes from Wikidata.")} }
            }
            Chapter { title: words.tr("Policies"), about: words.tr("Where to find our legal documents."),
                Document { symbol: Symbol::Privacy, title: words.tr("Privacy Policy"), name: "privacy" }
                hr {}
                Document { symbol: Symbol::Terms, title: words.tr("Terms of Service"), name: "terms" }
            }
        }
    }
}

/// A legal page, opened outside the app.
#[component]
fn Document(symbol: Symbol, title: &'static str, name: &'static str) -> Element {
    let words = use_words();
    rsx! {
        a { class: "about-link", href: address(name, words.lang()),
            Icon { symbol, size: 18 }
            span { {title} }
            Icon { symbol: Symbol::OpenOutside, size: 16 }
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_model_i18n::Lang;

    use super::address;

    #[test]
    fn a_page_opens_in_spanish_only_for_spanish() {
        assert_eq!(
            address("privacy", Lang::Spanish),
            "https://renar.app/es/privacy/"
        );
        for lang in [
            Lang::English,
            Lang::Galician,
            Lang::Portuguese,
            Lang::Brazilian,
            Lang::Esperanto,
        ] {
            assert_eq!(address("terms", lang), "https://renar.app/terms/");
        }
    }
}
