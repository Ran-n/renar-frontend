/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.329762
+ Revised: 	2026/12/25 02:50:27.329762
*/

//! What each of the numbers a reader types is.

use renar_model_api::{Entry, EntryChange};
use renar_model_i18n::fill;
use renar_ui_home::wording::books::typed_page;
use renar_ui_shared::Words;

/// Which of the two.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Number {
    /// The page the reader is at.
    Page,
    /// How many pages the reader's own edition has.
    EditionPages,
}

impl Number {
    /// Its name, a text to translate.
    pub const fn label(self) -> &'static str {
        match self {
            Self::Page => "Page",
            Self::EditionPages => "My edition",
        }
    }

    /// What `entry` has; `None` where the reader gave none.
    pub fn stored(self, entry: &Entry) -> Option<i32> {
        match self {
            Self::Page => Some(entry.pages_read),
            Self::EditionPages => entry.edition_pages.filter(|&pages| pages > 0),
        }
    }

    /// The number typed, `Some(None)` for none; `None` for what isn't one. Only the page always is a number.
    pub fn read(self, text: &str) -> Option<Option<i32>> {
        match self {
            Self::Page => typed_page(text).map(Some),
            Self::EditionPages if text.trim().is_empty() => Some(None),
            Self::EditionPages => typed_page(text).filter(|&pages| pages > 0).map(Some),
        }
    }

    /// The change of an entry that saves `number`.
    pub fn change(self, number: Option<i32>) -> EntryChange {
        let mut change = EntryChange::default();
        match self {
            Self::Page => change.pages_read = Some(number),
            Self::EditionPages => change.edition_pages = Some(number),
        }
        change
    }

    /// What stands after the number.
    pub fn suffix(self, entry: &Entry, words: Words) -> Option<String> {
        match self {
            Self::EditionPages => Some(words.tr("pages").to_owned()),
            Self::Page => {
                let total = entry.pages_total.filter(|&total| total > 0)?;
                let total = total.to_string();
                Some(fill(words.tr("of {total}"), &[("total", &total)]))
            }
        }
    }
}

/// `number` as the field shows it.
pub fn written(number: Option<i32>) -> String {
    number.map_or_else(String::new, |number| number.to_string())
}

#[cfg(test)]
mod tests {
    use renar_model_api::EntryChange;
    use serde_json::json;

    use super::{Number, written};
    use crate::testing::entry;

    #[test]
    fn the_page_is_always_a_number_and_an_edition_may_have_none() {
        assert_eq!(Number::Page.read("0"), Some(Some(0)));
        assert_eq!(Number::Page.read(""), None);
        assert_eq!(Number::EditionPages.read(" "), Some(None));
        assert_eq!(Number::EditionPages.read("0"), None);
        assert_eq!(Number::EditionPages.read(" 320 "), Some(Some(320)));
        assert_eq!(Number::EditionPages.read("many"), None);
    }

    #[test]
    fn an_edition_without_pages_shows_an_empty_field() {
        let own = entry(&json!({"pages_read": 0, "edition_pages": 0}));
        assert_eq!(written(Number::Page.stored(&own)), "0");
        assert_eq!(written(Number::EditionPages.stored(&own)), "");
    }

    #[test]
    fn an_emptied_field_clears_the_number() {
        let cleared = EntryChange {
            edition_pages: Some(None),
            ..EntryChange::default()
        };
        assert_eq!(Number::EditionPages.change(None), cleared);
    }
}
