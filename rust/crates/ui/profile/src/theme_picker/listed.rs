/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:34.700969
+ Revised: 	2026/12/25 02:50:34.700969
*/

//! Which themes the picker lists.

use renar_model_theme::{BuiltIn, Mode};
use renar_platform_settings::Settings;
use renar_ui_shared::Words;

/// Which themes the picker lists, by account.
pub const FILTER: &str = "renar.theme_picker.mode";

/// Which themes are listed.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum Listed {
    /// Every one.
    #[default]
    All,
    /// The light or the dark ones.
    Only(Mode),
}

impl Listed {
    /// What can be chosen.
    pub const CHOICES: [Self; 3] = [Self::All, Self::Only(Mode::Light), Self::Only(Mode::Dark)];

    /// What it is saved as.
    pub const fn code(self) -> &'static str {
        match self {
            Self::All => "all",
            Self::Only(Mode::Light) => "light",
            Self::Only(Mode::Dark) => "dark",
        }
    }

    /// Its name, translated.
    pub fn label(self, words: Words) -> &'static str {
        match self {
            Self::All => words.tr("All"),
            Self::Only(Mode::Light) => words.tr("Light"),
            Self::Only(Mode::Dark) => words.tr("Dark"),
        }
    }

    /// What account `user` chose.
    pub fn saved(settings: &Settings, user: i64) -> Self {
        let code = settings.get::<String>(&format!("{FILTER}.{user}"));
        let mut choices = Self::CHOICES.into_iter();
        choices
            .find(|choice| code.as_deref() == Some(choice.code()))
            .unwrap_or_default()
    }

    /// Whether it lists `theme`.
    pub fn has(self, theme: &BuiltIn) -> bool {
        match self {
            Self::All => true,
            Self::Only(mode) => theme.light == (mode == Mode::Light),
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_model_theme::{BUILT_IN, Mode};
    use renar_platform_settings::Settings;

    use super::{FILTER, Listed};

    #[test]
    fn the_filter_splits_the_themes_and_is_remembered_by_account() {
        let count = |listed: Listed| BUILT_IN.iter().filter(|theme| listed.has(theme)).count();
        let (light, dark) = (Listed::Only(Mode::Light), Listed::Only(Mode::Dark));
        assert!(count(light) > 0 && count(dark) > 0);
        assert_eq!(count(light) + count(dark), count(Listed::All));
        let settings = Settings::default();
        settings.set(&format!("{FILTER}.7"), &light.code());
        assert_eq!(Listed::saved(&settings, 7), light);
        assert_eq!(Listed::saved(&settings, 8), Listed::All);
        settings.set(&format!("{FILTER}.7"), &"purple");
        assert_eq!(Listed::saved(&settings, 7), Listed::All);
    }
}
