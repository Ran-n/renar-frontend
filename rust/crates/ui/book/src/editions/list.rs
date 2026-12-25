/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.100018
+ Revised: 	2026/12/25 02:50:27.100018
*/

//! The book's editions, the ones in the app's language first.

use dioxus::prelude::*;
use renar_model_api::Edition;
use renar_model_i18n::Lang;
use renar_ui_home::wording::editions::{edition_details, language_name, marc_code};
use renar_ui_shared::{Icon, Loading, Picture, Symbol, use_words};
use renar_ui_talk::Failure;

use super::picker::{Picker, Rows};

/// Where the editions in other languages than the app's start.
fn others_from(editions: &[Edition], lang: Lang) -> Option<usize> {
    let own = Some(marc_code(lang));
    let mut languages = editions.iter().map(|edition| edition.language.as_deref());
    languages.position(|language| language != own)
}

/// An edition's facts with its language: `Northern Press · 2002 · 576 pages · Español`.
fn facts(edition: &Edition, lang: Lang) -> String {
    let language = edition.language.as_deref().map(language_name);
    let language = language.unwrap_or_default().to_owned();
    let parts = [edition_details(edition, lang), language];
    let parts: Vec<_> = parts.into_iter().filter(|part| !part.is_empty()).collect();
    parts.join(" · ")
}

/// The list. `current` is the reader's edition; `onpick` gets the id of the one pressed.
#[component]
pub fn Editions(picker: Picker, current: Option<i64>, onpick: EventHandler<i64>) -> Element {
    let words = use_words();
    let rows = picker.rows.read();
    let editions = match &*rows {
        Rows::Waiting => return rsx! { Loading {} },
        Rows::Failed(why) => {
            return rsx! { Failure { text: why.clone(), onretry: move |()| picker.load() } };
        }
        Rows::Listed(editions) => editions,
    };
    if editions.is_empty() {
        return rsx! { p { class: "book-dim", {words.tr("No editions listed")} } };
    }
    let others = others_from(editions, words.lang());
    rsx! {
        for (at , edition) in editions.iter().enumerate() {
            Row {
                key: "{edition.edition_id}", edition: edition.clone(), is_current: current == Some(edition.edition_id),
                starts_others: others == Some(at), onpick,
            }
        }
        if *picker.has_more.read() {
            button { class: "text", r#type: "button", disabled: *picker.loading.read(), onclick: move |_| picker.load(),
                {words.tr("Show more")}
            }
        }
    }
}

/// One edition, under a heading when the other languages start with it.
#[component]
fn Row(
    edition: Edition,
    is_current: bool,
    starts_others: bool,
    onpick: EventHandler<i64>,
) -> Element {
    let words = use_words();
    let id = edition.edition_id;
    let symbol = if is_current {
        Symbol::Check
    } else {
        Symbol::Circle
    };
    rsx! {
        if starts_others {
            p { class: "book-dim", {words.tr("Other languages")} }
        }
        button { class: "book-row", r#type: "button", aria_pressed: is_current, disabled: is_current, onclick: move |_| onpick.call(id),
            div { class: "book-thumb", Picture { path: edition.poster_url.clone(), fallback: Symbol::Book } }
            span { {facts(&edition, words.lang())} }
            Icon { symbol, size: 18 }
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::Edition;
    use renar_model_i18n::Lang;

    use super::{facts, others_from};

    fn edition(language: Option<&str>) -> Edition {
        Edition {
            language: language.map(Into::into),
            publish_year: Some(2002),
            ..Edition::default()
        }
    }

    #[test]
    fn the_other_languages_start_at_the_first_edition_not_in_the_apps() {
        let editions = [edition(Some("glg")), edition(None), edition(Some("eng"))];
        assert_eq!(others_from(&editions, Lang::Galician), Some(1));
        assert_eq!(others_from(&editions, Lang::English), Some(0));
        assert_eq!(others_from(&editions[..1], Lang::Galician), None);
    }

    #[test]
    fn an_edition_names_its_language_when_it_is_known() {
        assert_eq!(
            facts(&edition(Some("spa")), Lang::English),
            "2002 · Español"
        );
        assert_eq!(facts(&edition(None), Lang::English), "2002");
    }
}
