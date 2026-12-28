/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:42:17.493369
+ Revised: 	2026/12/28 07:30:15.342298
*/

//! The language the screens speak.

use dioxus::prelude::*;
use renar_model_i18n::Lang;
use renar_platform_api::ApiError;

/// The app's texts in the language in use, shared through the context. Reading a text redraws the reader when the
/// language changes.
#[derive(Clone, Copy, PartialEq)]
pub struct Words(Signal<Lang>);

impl Words {
    /// Texts in the language `lang` holds.
    #[must_use]
    pub const fn new(lang: Signal<Lang>) -> Self {
        Self(lang)
    }

    /// The language in use.
    #[must_use]
    pub fn lang(self) -> Lang {
        *self.0.read()
    }

    /// Speaks `lang` from now on.
    pub fn speak(mut self, lang: Lang) {
        self.0.set(lang);
    }

    /// `english` in the language in use.
    #[must_use]
    pub fn tr(self, english: &'static str) -> &'static str {
        self.lang().tr(english)
    }

    /// The genre `name`, as the server sent it, in the language in use.
    #[must_use]
    pub fn genre(self, name: &str) -> &str {
        self.lang().genre(name)
    }

    /// What the reader is shown for `error`.
    #[must_use]
    pub fn error(self, error: &ApiError) -> String {
        error.text(self.lang())
    }
}

/// The name, for a screen reader, of a button that does `action` to `what`, where others do the same to other things:
/// "Delete: Quiet ones". Both are in the reader's language already.
#[must_use]
pub fn said_of(action: &str, what: &str) -> String {
    if what.is_empty() {
        return action.to_owned();
    }
    format!("{action}: {what}")
}

/// The texts in use.
#[must_use]
pub fn use_words() -> Words {
    use_context::<Words>()
}

#[cfg(test)]
mod tests {
    use super::said_of;

    #[test]
    fn a_button_says_what_it_acts_on_when_that_has_a_name() {
        assert_eq!(said_of("Delete", "Quiet ones"), "Delete: Quiet ones");
        assert_eq!(said_of("Delete", ""), "Delete");
    }
}
