/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.270395
+ Revised: 	2026/12/28 06:59:46.748748
*/

//! What both screens are made of.

use dioxus::prelude::*;
use renar_model_i18n::{Lang, fill, server_text};
use renar_ui_shared::{Icon, IconButton, Nav, Symbol, use_words};

/// A screen named `title`, a text to translate, with its `symbol` large at the top.
#[component]
pub fn Page(title: &'static str, symbol: Symbol, children: Element) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    rsx! {
        div { class: "screen",
            header { class: "bar",
                IconButton { symbol: Symbol::Back, label: "Back", onclick: move |_| nav.back() }
                h1 { {words.tr(title)} }
            }
            main { class: "page data",
                span { class: "data-emblem", Icon { symbol, size: 36 } }
                h2 { {words.tr(title)} }
                {children}
            }
        }
    }
}

/// `line` with why a job failed: in the server's words when the app can translate them, else a general one.
pub fn failure(line: &'static str, why: Option<&str>, lang: Lang) -> String {
    tracing::debug!(why, "a job on the server failed");
    let why = why.and_then(|why| server_text(why, lang));
    let why = why.unwrap_or_else(|| lang.tr("Something went wrong").to_owned());
    fill(lang.tr(line), &[("error", &why)])
}

#[cfg(test)]
mod tests {
    use renar_model_i18n::Lang;

    use super::failure;

    #[test]
    fn a_reason_the_app_has_no_words_for_is_never_shown() {
        let line = failure(
            "Export failed: {error}",
            Some("disk quota: 3"),
            Lang::English,
        );
        assert_eq!(line, "Export failed: Something went wrong");
        assert_eq!(failure("Export failed: {error}", None, Lang::English), line);
    }

    #[test]
    fn an_import_that_was_stopped_says_what_the_server_said() {
        let why = [
            "This file has too many titles to import: 100,000 is the most.",
            "This file has too many comments to import: 20,000 is the most.",
            "The import took too long and was stopped. What it had imported by then is kept.",
        ];
        for why in why {
            for lang in Lang::ALL {
                let line = failure("Import failed: {error}", Some(why), lang);
                assert!(line.ends_with(lang.tr(why)), "{lang:?}: {line}");
            }
        }
    }
}
