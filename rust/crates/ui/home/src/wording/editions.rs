/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:30.492586
+ Revised: 	2026/12/26 00:30:49.668332
*/

//! The words for a book's editions.

use renar_model_api::{Edition, EditionSource, Entry};
use renar_model_i18n::{Lang, fill};

use super::books::pages_text;

/// `lang` as editions name languages (MARC codes).
#[must_use]
pub const fn marc_code(lang: Lang) -> &'static str {
    match lang {
        Lang::English => "eng",
        Lang::Galician => "glg",
        Lang::Portuguese | Lang::Brazilian => "por",
        Lang::Spanish => "spa",
        Lang::Esperanto => "epo",
    }
}

/// An edition's language as its own speakers name it; the code itself for one not listed.
#[must_use]
pub fn language_name(code: &str) -> &str {
    match code {
        "eng" => "English",
        "spa" => "Español",
        "glg" => "Galego",
        "por" => "Português",
        "epo" => "Esperanto",
        "fra" => "Français",
        "deu" => "Deutsch",
        "ita" => "Italiano",
        "cat" => "Català",
        other => other,
    }
}

/// An edition's facts: `Minotaur · 2002 · 576 pages`, without those not known.
#[must_use]
pub fn edition_details(edition: &Edition, lang: Lang) -> String {
    let known = |count: Option<i32>| count.filter(|&count| count > 0);
    let parts = [
        edition.publisher.clone(),
        known(edition.publish_year).map(|year| year.to_string()),
        known(edition.page_count).map(|count| pages_text(count, lang)),
    ];
    let parts = parts.into_iter().flatten().filter(|part| !part.is_empty());
    parts.collect::<Vec<_>>().join(" · ")
}

/// The book page's line about the chosen edition, with the reader's own page count; an invitation when there is none.
#[must_use]
pub fn edition_line(entry: &Entry, lang: Lang) -> String {
    let edition = entry.edition.as_ref();
    let edition = edition.map(|edition| edition_details(edition, lang));
    let own = entry.edition_pages.filter(|&count| count > 0).map(|count| {
        if count == 1 {
            return lang.tr("1 page (your count)").to_owned();
        }
        fill(
            lang.tr("{n} pages (your count)"),
            &[("n", &count.to_string())],
        )
    });
    let parts = [edition, own].into_iter().flatten();
    let parts: Vec<_> = parts.filter(|part| !part.is_empty()).collect();
    if parts.is_empty() {
        return lang.tr("Choose your edition").to_owned();
    }
    fill(
        lang.tr("Edition: {details}"),
        &[("details", &parts.join(" · "))],
    )
}

/// The tag beside the edition, in English, a text to translate; none on one the reader picked.
#[must_use]
pub const fn edition_tag(source: Option<EditionSource>) -> Option<&'static str> {
    match source {
        Some(EditionSource::Guess) => Some("Guessed"),
        Some(EditionSource::Isbn) => Some("Scanned"),
        Some(EditionSource::Picked) | None => None,
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::Edition;
    use renar_model_i18n::Lang;
    use serde_json::json;

    use super::{edition_details, edition_line, language_name, marc_code};
    use crate::testing::entry;

    const EN: Lang = Lang::English;

    #[test]
    fn an_edition_says_what_is_known_of_it() {
        let mut edition = Edition {
            publisher: Some("Northern Press".into()),
            publish_year: Some(2002),
            page_count: Some(576),
            ..Edition::default()
        };
        assert_eq!(
            edition_details(&edition, EN),
            "Northern Press · 2002 · 576 pages"
        );
        edition.publisher = None;
        edition.page_count = Some(0);
        assert_eq!(edition_details(&edition, EN), "2002");
    }

    #[test]
    fn the_line_has_the_readers_own_count_or_an_invitation() {
        let line = |fields| edition_line(&entry(&fields), EN);
        assert_eq!(line(json!({})), "Choose your edition");
        assert_eq!(
            line(json!({"edition_pages": 1})),
            "Edition: 1 page (your count)"
        );
        let both =
            json!({"edition": {"edition_id": 1, "publish_year": 2002}, "edition_pages": 300});
        assert_eq!(line(both), "Edition: 2002 · 300 pages (your count)");
    }

    #[test]
    fn a_language_goes_by_its_own_name() {
        for lang in Lang::ALL {
            // an edition doesn't say which Portuguese it is in
            let own = lang.native_name().split(" (").next();
            assert_eq!(Some(language_name(marc_code(lang))), own);
        }
        assert_eq!(language_name("jpn"), "jpn");
    }
}
