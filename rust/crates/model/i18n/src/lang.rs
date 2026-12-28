/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:08:47.043233
+ Revised: 	2026/12/28 12:19:20.790095
*/

//! The languages, looking a text up in one, and filling its placeholders.

use crate::locales::{EO, ES, GL, PT, PT_BR};

/// A language the app speaks.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Default)]
pub enum Lang {
    /// English, the texts' own wording.
    #[default]
    English,
    /// Galician.
    Galician,
    /// European Portuguese.
    Portuguese,
    /// Brazilian Portuguese, which the server doesn't know: to it this is Portuguese.
    Brazilian,
    /// Spanish.
    Spanish,
    /// Esperanto.
    Esperanto,
}

impl Lang {
    /// Every language, in the order the settings list them.
    pub const ALL: [Self; 6] = [
        Self::English,
        Self::Galician,
        Self::Portuguese,
        Self::Brazilian,
        Self::Spanish,
        Self::Esperanto,
    ];

    /// The tag it is saved under on this device and marked with on a page.
    #[must_use]
    pub const fn tag(self) -> &'static str {
        match self {
            Self::English => "en",
            Self::Galician => "gl",
            Self::Portuguese => "pt",
            Self::Brazilian => "pt-BR",
            Self::Spanish => "es",
            Self::Esperanto => "eo",
        }
    }

    /// The code the server knows it by. It has one Portuguese for both.
    #[must_use]
    pub const fn server_code(self) -> &'static str {
        match self {
            Self::Brazilian => Self::Portuguese.tag(),
            other => other.tag(),
        }
    }

    /// Its name in itself, never translated.
    #[must_use]
    pub const fn native_name(self) -> &'static str {
        match self {
            Self::English => "English",
            Self::Galician => "Galego",
            Self::Portuguese => "Português (Portugal)",
            Self::Brazilian => "Português (Brasil)",
            Self::Spanish => "Español",
            Self::Esperanto => "Esperanto",
        }
    }

    /// The language of a tag, or `None` for one the app doesn't speak. The server's codes are tags too.
    #[must_use]
    pub fn from_tag(tag: &str) -> Option<Self> {
        Self::ALL.into_iter().find(|lang| lang.tag() == tag)
    }

    /// The Portuguese of a device whose languages are `tags` (`pt-BR`), the favourite one first: the region of its own
    /// Portuguese decides, else the device's first region. Only Brazil has the Brazilian one.
    #[must_use]
    pub fn portuguese_of<Tag: AsRef<str>>(tags: &[Tag]) -> Self {
        let regions = || tags.iter().filter_map(|tag| region(tag.as_ref()));
        let own = regions().find(|(language, _)| language.eq_ignore_ascii_case("pt"));
        match own.or_else(|| regions().next()) {
            Some((_, region)) if region.eq_ignore_ascii_case("BR") => Self::Brazilian,
            _ => Self::Portuguese,
        }
    }

    /// `number` with one decimal, as this language writes it: "5.0" or "5,0".
    #[must_use]
    pub fn tenths(self, number: f64) -> String {
        let text = format!("{number:.1}");
        match self {
            Self::English => text,
            Self::Galician
            | Self::Portuguese
            | Self::Brazilian
            | Self::Spanish
            | Self::Esperanto => text.replace('.', ","),
        }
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
            Self::Brazilian => PT_BR,
            Self::Spanish => ES,
            Self::Esperanto => EO,
        }
    }
}

/// The language and the region of a tag: `zh` and `CN` of `zh-Hans-CN`; `None` without a region.
fn region(tag: &str) -> Option<(&str, &str)> {
    let (language, rest) = tag.split_once(['-', '_'])?;
    let mut parts = rest.split(['-', '_']);
    let region = parts
        .find(|part| part.len() == 2 && part.bytes().all(|byte| byte.is_ascii_alphabetic()))?;
    Some((language, region))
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
