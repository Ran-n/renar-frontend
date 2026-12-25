/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:08:47.154257
+ Revised: 	2026/12/24 23:08:47.154257
*/

//! The server's error details, which it sends in English, in the reader's language.

use std::sync::LazyLock;

use regex_lite::Regex;

use crate::server_details::{ALIASES, PATTERNS};
use crate::{Lang, fill};

static MATCHERS: LazyLock<Vec<(Regex, &str)>> = LazyLock::new(|| {
    let matchers = PATTERNS.iter().map(|(pattern, key)| {
        let whole = Regex::new(&format!("^(?:{pattern})$")).expect("texts.py wrote a pattern");
        (whole, *key)
    });
    matchers.collect()
});

/// `detail` in `lang`, or `None` when the app has no words for it: the caller then shows its own general line, so
/// English never reaches a screen in another language.
#[must_use]
pub fn server_text(detail: &str, lang: Lang) -> Option<String> {
    let alias = ALIASES.iter().find(|(technical, _)| *technical == detail);
    let key = alias.map_or(detail, |(_, plain)| plain);
    if let Some(text) = lang.find(key) {
        return Some(text.to_owned());
    }
    with_values(detail, lang).or_else(|| of_a_field(detail, lang))
}

fn with_values(detail: &str, lang: Lang) -> Option<String> {
    let (matcher, found, key) = MATCHERS
        .iter()
        .find_map(|(matcher, key)| Some((matcher, matcher.captures(detail)?, *key)))?;
    let names = matcher.capture_names().flatten();
    let values: Vec<_> = names
        .filter_map(|name| Some((name, found.name(name)?.as_str())))
        .collect();
    Some(fill(lang.tr(key), &values))
}

/// A refused form field (`username: …`) whose message the app knows on its own.
fn of_a_field(detail: &str, lang: Lang) -> Option<String> {
    let (field, message) = detail.split_once(": ")?;
    let is_name = field.chars().all(|c| c.is_alphanumeric() || c == '_');
    is_name
        .then(|| lang.find(message))
        .flatten()
        .map(str::to_owned)
}
