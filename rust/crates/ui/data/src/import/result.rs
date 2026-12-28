/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.125134
+ Revised: 	2026/12/28 07:30:12.952491
*/

//! What an import brought in.

use std::collections::BTreeMap;

use dioxus::prelude::*;
use renar_model_i18n::{Lang, fill};
use renar_ui_shared::{Icon, IconButton, Nav, Screen, Symbol, use_words};
use serde_json::Value;

use super::kinds::{Extra, kind};

/// The server's numbers, by name.
pub type Summary = BTreeMap<String, Value>;

fn count(summary: &Summary, field: &str) -> i64 {
    summary.get(field).and_then(Value::as_i64).unwrap_or(0)
}

/// `number` with a mark between every three digits, as `lang` writes it.
fn grouped(number: i64, lang: Lang) -> String {
    let mark = match lang {
        Lang::English => ',',
        Lang::Galician | Lang::Portuguese | Lang::Brazilian | Lang::Spanish => '.',
        Lang::Esperanto => '\u{a0}', // so the number never wraps
    };
    let digits = number.unsigned_abs().to_string();
    let mut out = String::from(if number < 0 { "-" } else { "" });
    for (at, digit) in digits.chars().enumerate() {
        if at > 0 && (digits.len() - at).is_multiple_of(3) {
            out.push(mark);
        }
        out.push(digit);
    }
    out
}

/// The line of what was there already or couldn't be brought in.
fn extras(extras: &[Extra], summary: &Summary, lang: Lang) -> String {
    let line = |(many, one, field): &Extra| match (count(summary, field), one) {
        (0, _) => None,
        (1, Some(one)) => Some(lang.tr(one).to_owned()),
        (n, _) => Some(fill(lang.tr(many), &[("n", &n.to_string())])),
    };
    extras
        .iter()
        .filter_map(line)
        .collect::<Vec<_>>()
        .join(" · ")
}

/// The titles the server couldn't find.
fn unmatched(summary: &Summary) -> Vec<String> {
    let titles = summary.get("unmatched").and_then(Value::as_array);
    let titles = titles.into_iter().flatten().filter_map(Value::as_str);
    titles.map(str::to_owned).collect()
}

/// The result, instead of everything else on the screen.
#[component]
pub fn Complete(kind: String, summary: Summary) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let known = self::kind(Some(kind.as_str()));
    let extras = extras(known.extras, &summary, words.lang());
    let library = words.tr("Go to library");
    rsx! {
        div { class: "screen",
            header { class: "bar",
                IconButton { symbol: Symbol::Back, label: "Back", onclick: move |_| nav.back() }
                h1 { {words.tr("Import")} }
            }
            main { class: "page data",
                span { class: "data-tick", Icon { symbol: Symbol::Tick, size: 26 } }
                h2 { role: "status", {words.tr("Import complete")} }
                ul { class: "data-counts",
                    for (symbol , label , field) in known.counts.iter().copied() {
                        li { key: "{field}",
                            span { class: "data-round", Icon { symbol, size: 17 } }
                            span { {words.tr(label)} }
                            b { {grouped(count(&summary, field), words.lang())} }
                        }
                    }
                }
                if !extras.is_empty() {
                    p { class: "dim", {extras} }
                }
                Errors { count: count(&summary, "errors") }
                Unmatched { titles: unmatched(&summary) }
                button { class: "primary data-main", r#type: "button", aria_label: library, title: library,
                    onclick: move |_| nav.go(Screen::Library),
                    Icon { symbol: Symbol::Library }
                }
            }
        }
    }
}

#[component]
fn Errors(count: i64) -> Element {
    let words = use_words();
    let line = words.tr("{n} failed due to a server error, try re-running the import");
    rsx! {
        if count > 0 {
            div { class: "data-box data-errors",
                Icon { symbol: Symbol::Problem, size: 16 }
                span { {fill(line, &[("n", &count.to_string())])} }
            }
        }
    }
}

#[component]
fn Unmatched(titles: Vec<String>) -> Element {
    let words = use_words();
    let count = titles.len().to_string();
    rsx! {
        if !titles.is_empty() {
            section { class: "data-box",
                strong { {fill(words.tr("Couldn't match ({n})"), &[("n", &count)])} }
                p { {words.tr("These may not be in the catalog yet, or the title didn't match closely enough. Try re-running the import later.")} }
                div { class: "data-titles",
                    for (at , title) in titles.into_iter().enumerate() {
                        span { key: "{at}", dir: "auto", {title} }
                    }
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_model_i18n::Lang;
    use serde_json::json;

    use super::super::kinds::kind;
    use super::{Summary, extras, grouped, unmatched};

    fn summary(value: serde_json::Value) -> Summary {
        serde_json::from_value(value).expect("an object")
    }

    #[test]
    fn thousands_are_marked_as_each_language_does() {
        assert_eq!(grouped(999, Lang::English), "999");
        assert_eq!(grouped(1_234_567, Lang::English), "1,234,567");
        assert_eq!(grouped(12_345, Lang::Galician), "12.345");
        assert_eq!(grouped(12_345, Lang::Brazilian), "12.345");
        assert_eq!(grouped(1_000, Lang::Esperanto), "1\u{a0}000");
    }

    #[test]
    fn one_and_many_have_their_own_words_and_none_has_no_line() {
        let known = kind(Some("tvtime"));
        let line = |value| extras(known.extras, &summary(value), Lang::English);
        assert_eq!(
            line(json!({"updated": 1, "skipped": 1})),
            "1 updated with new data · 1 already in your library"
        );
        assert_eq!(line(json!({"updated": 3})), "3 updated with new data");
        assert_eq!(line(json!({"updated": 0})), "");
    }

    #[test]
    fn the_titles_not_found_are_listed() {
        let found = unmatched(&summary(
            json!({"unmatched": ["Winter Meridian"], "errors": 2}),
        ));
        assert_eq!(found, ["Winter Meridian"]);
        assert!(unmatched(&Summary::new()).is_empty());
    }
}
