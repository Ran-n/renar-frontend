/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:08:47.043233
+ Revised: 	2026/12/24 23:08:47.043233
*/

//! The languages, looking a text up in one, and filling its placeholders.

use crate::locales::{EO, ES, GL, PT};

/// A language the app speaks.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Default)]
pub enum Lang {
    /// English, the texts' own wording.
    #[default]
    English,
    /// Galician.
    Galician,
    /// Portuguese.
    Portuguese,
    /// Spanish.
    Spanish,
    /// Esperanto.
    Esperanto,
}

impl Lang {
    /// Every language, in the order the settings list them.
    pub const ALL: [Self; 5] = [
        Self::English,
        Self::Galician,
        Self::Portuguese,
        Self::Spanish,
        Self::Esperanto,
    ];

    /// The code it is saved and sent to the server as.
    #[must_use]
    pub const fn code(self) -> &'static str {
        match self {
            Self::English => "en",
            Self::Galician => "gl",
            Self::Portuguese => "pt",
            Self::Spanish => "es",
            Self::Esperanto => "eo",
        }
    }

    /// Its name in itself, never translated.
    #[must_use]
    pub const fn native_name(self) -> &'static str {
        match self {
            Self::English => "English",
            Self::Galician => "Galego",
            Self::Portuguese => "Português",
            Self::Spanish => "Español",
            Self::Esperanto => "Esperanto",
        }
    }

    /// The language of a code, or `None` for one the app doesn't speak.
    #[must_use]
    pub fn from_code(code: &str) -> Option<Self> {
        Self::ALL.into_iter().find(|lang| lang.code() == code)
    }

    /// `english` in this language, or as it is when the table has no words for it.
    #[must_use]
    pub fn tr(self, english: &str) -> &str {
        self.find(english).unwrap_or(english)
    }

    /// `english` in this language, or `None` when it isn't one of the app's texts.
    pub(crate) fn find(self, english: &str) -> Option<&'static str> {
        let table = self.table();
        let at = table.binary_search_by_key(&english, |(key, _)| key).ok()?;
        let (key, text) = table[at];
        Some(if self == Self::English { key } else { text })
    }

    /// Every text with its English wording first, sorted by it. English has no table of its own: any other's keys are
    /// its texts.
    #[must_use]
    pub const fn table(self) -> &'static [(&'static str, &'static str)] {
        match self {
            Self::English | Self::Galician => GL,
            Self::Portuguese => PT,
            Self::Spanish => ES,
            Self::Esperanto => EO,
        }
    }
}

/// `text` with each `{name}` replaced by its value. A value is never searched for placeholders, and a placeholder no
/// value names stays as it is.
#[must_use]
pub fn fill(text: &str, values: &[(&str, &str)]) -> String {
    let mut out = String::with_capacity(text.len());
    let mut rest = text;
    while let Some((before, after)) = rest.split_once('{') {
        out.push_str(before);
        let named = after.split_once('}').and_then(|(name, rest)| {
            let (_, value) = values.iter().find(|(known, _)| *known == name)?;
            Some((*value, rest))
        });
        if let Some((value, after)) = named {
            out.push_str(value);
            rest = after;
        } else {
            out.push('{');
            rest = after;
        }
    }
    out.push_str(rest);
    out
}
