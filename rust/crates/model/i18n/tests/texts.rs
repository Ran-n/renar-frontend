/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:08:47.193783
+ Revised: 	2026/12/28 06:59:45.877166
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
fn a_tag_names_its_language() {
    for lang in Lang::ALL {
        assert_eq!(Lang::from_tag(lang.tag()), Some(lang));
    }
    assert_eq!(Lang::from_tag("fr"), None);
}

#[test]
fn the_server_gets_only_codes_it_knows() {
    let codes = Lang::ALL.map(Lang::server_code);
    assert_eq!(codes, ["en", "gl", "pt", "pt", "es", "eo"]);
}

#[test]
fn a_device_in_brazil_has_the_brazilian_portuguese() {
    for device in [
        &["pt-BR"][..],
        &["en-US", "pt_BR"],
        &["en-BR"],
        &["pt", "pt-br"],
    ] {
        assert_eq!(Lang::portuguese_of(device), Lang::Brazilian, "{device:?}");
    }
    for device in [
        &["pt-PT"][..],
        &["pt-PT", "pt-BR"],
        &["en-BR", "pt-PT"],
        &["pt-AO"],
        &["es-ES", "en-BR"],
        &["pt"],
        &[],
    ] {
        assert_eq!(Lang::portuguese_of(device), Lang::Portuguese, "{device:?}");
    }
}

/// The words `text` is made of, in small letters.
fn words(text: &str) -> impl Iterator<Item = String> {
    let words = text.split(|letter: char| !letter.is_alphanumeric());
    words.filter(|word| !word.is_empty()).map(str::to_lowercase)
}

/// Words only European Portuguese has.
const EUROPEAN: [&str; 16] = [
    "ecrã",
    "ficheiro",
    "telemóvel",
    "utilizador",
    "separador",
    "partilhar",
    "guardar",
    "registo",
    "equipa",
    "câmara",
    "definições",
    "eliminar",
    "género",
    "géneros",
    "predefinido",
    "transferir",
];
/// Words only Brazilian Portuguese has, in an app.
const BRAZILIAN: [&str; 18] = [
    "tela",
    "arquivo",
    "celular",
    "usuário",
    "senha",
    "aba",
    "compartilhar",
    "salvar",
    "registro",
    "equipe",
    "câmera",
    "configurações",
    "excluir",
    "gênero",
    "gêneros",
    "padrão",
    "baixar",
    "você",
];

#[test]
fn neither_portuguese_has_the_other_s_words() {
    for (lang, foreign) in [
        (Lang::Brazilian, &EUROPEAN[..]),
        (Lang::Portuguese, &BRAZILIAN[..]),
    ] {
        for (key, text) in lang.table() {
            let found = words(text).find(|word| foreign.contains(&word.as_str()));
            assert_eq!(found, None, "{lang:?}: {key}");
        }
    }
}

/// "—" stands for a value there isn't; in a sentence a full stop, a colon or a comma does its work.
#[test]
fn no_text_has_a_dash_for_punctuation() {
    let has_dash = |text: &str| text != "—" && text.contains('—');
    for lang in Lang::ALL {
        for (key, text) in lang.table() {
            assert!(!has_dash(key) && !has_dash(text), "{lang:?}: {key}");
        }
    }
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
fn the_server_s_words_with_a_dash_are_shown_without_it() {
    for detail in [
        "Code has expired — request a new one",
        "Email already confirmed — use the profile email-change flow instead",
        "Human verification failed — please try again",
        "Session expired — reload the register page",
        "That title was just linked by another request — refresh and try again",
        "Too many attempts — request a new code",
        "You already have 'Low Tide' tracked in your library under that catalog match — remove one of the two duplicate \
         entries instead of relinking.",
        "You already reviewed this title — edit your existing review instead",
    ] {
        for lang in Lang::ALL {
            let shown = server_text(detail, lang);
            assert!(
                shown.is_some_and(|text| !text.contains('—')),
                "{lang:?}: {detail}"
            );
        }
    }
}

#[test]
fn why_an_import_was_refused_or_stopped_is_said_in_every_language() {
    for detail in [
        "This file has too many titles to import: 100,000 is the most.",
        "This file has too many comments to import: 20,000 is the most.",
        "The import took too long and was stopped. What it had imported by then is kept.",
        "The upload took too long. Please try again on a faster connection.",
        "Import was interrupted by a server restart. Please re-run it.",
        "This account no longer exists.",
        "This account has been banned.",
    ] {
        let english = server_text(detail, Lang::English).expect(detail);
        for lang in Lang::ALL.into_iter().skip(1) {
            let shown = server_text(detail, lang).expect(detail);
            assert_ne!(shown, english, "{lang:?}");
        }
    }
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
