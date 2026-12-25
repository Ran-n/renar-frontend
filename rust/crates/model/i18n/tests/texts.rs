/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:08:47.193783
+ Revised: 	2026/12/24 23:08:47.193783
*/

//! The tables hold the same texts with the same placeholders, and lookups and server details come out as in the Flet app.

use std::collections::BTreeSet;

use renar_model_i18n::{Lang, fill, server_text};

fn placeholders(text: &str) -> BTreeSet<&str> {
    text.split('{')
        .skip(1)
        .filter_map(|rest| rest.split_once('}'))
        .map(|(name, _)| name)
        .collect()
}

#[test]
fn every_language_has_every_text_with_its_placeholders() {
    let keys: Vec<_> = Lang::English.table().iter().map(|(key, _)| *key).collect();
    assert!(
        keys.is_sorted(),
        "a lookup is a binary search: run texts.py"
    );
    for lang in Lang::ALL {
        let table = lang.table();
        assert!(
            table.iter().map(|(key, _)| *key).eq(keys.iter().copied()),
            "{lang:?}"
        );
        for (key, text) in table {
            assert!(!text.is_empty(), "{lang:?}: {key}");
            assert_eq!(placeholders(key), placeholders(text), "{lang:?}: {key}");
        }
    }
}

#[test]
fn a_text_is_found_in_each_language() {
    assert_eq!(Lang::English.tr("Library"), "Library");
    assert_eq!(Lang::Galician.tr("Monday"), "luns");
    assert_eq!(
        Lang::Spanish.tr("Press back again to exit"),
        "Pulsa atrás otra vez para salir"
    );
    assert_eq!(Lang::Esperanto.tr("no such text"), "no such text");
}

#[test]
fn a_code_names_its_language() {
    for lang in Lang::ALL {
        assert_eq!(Lang::from_code(lang.code()), Some(lang));
    }
    assert_eq!(Lang::from_code("fr"), None);
}

#[test]
fn only_named_placeholders_are_filled_and_only_once() {
    assert_eq!(fill("{a} of {b}", &[("a", "1"), ("b", "2")]), "1 of 2");
    assert_eq!(fill("{a} {b}", &[("a", "{b}"), ("b", "x")]), "{b} x");
    assert_eq!(fill("{c} {a", &[("a", "1")]), "{c} {a");
}

#[test]
fn a_server_detail_is_shown_in_the_readers_words() {
    let shown = |detail| server_text(detail, Lang::English);
    assert_eq!(shown("Not found").as_deref(), Some("Not found"));
    assert_eq!(
        shown("File too large").as_deref(),
        Some("That file is too large to import.")
    );
    assert_eq!(
        shown("S2E5 has not aired yet (air date: 2027-01-03)").as_deref(),
        Some("S2E5 has not aired yet (air date: 2027-01-03)")
    );
    assert_eq!(
        shown("new_password: String should have at least 8 characters").as_deref(),
        Some("The password must have at least 8 characters")
    );
    assert_eq!(
        shown("username: Username must not contain @").as_deref(),
        Some("Username must not contain @")
    );
    assert_eq!(shown("a detail nobody wrote down"), None);
}

#[test]
fn no_language_shows_a_server_detail_in_english() {
    for lang in Lang::ALL.into_iter().skip(1) {
        let text = server_text("Incorrect username or password", lang);
        assert!(
            text.is_some_and(|text| text != "Incorrect username or password"),
            "{lang:?}"
        );
    }
}
