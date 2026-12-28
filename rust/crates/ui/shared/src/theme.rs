/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:42:17.434086
+ Revised: 	2026/12/28 07:30:15.281722
*/

//! The colours the screens are painted in.

use renar_model_api::User;
use renar_model_theme::{BuiltIn, Custom, Hex, Look};
use renar_platform_settings::Settings;

use crate::Words;

/// Flet's keys: the built-in theme's name, and the custom one's JSON, which wins.
const NAME: &str = "renar.theme";
const CUSTOM: &str = "renar.custom_theme";

/// A theme somebody can pick.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Theme {
    /// One of the app's.
    BuiltIn(&'static BuiltIn),
    /// One they built, on this device only.
    Custom(Box<Custom>),
}

impl Theme {
    /// The theme this device was left with, or the default.
    #[must_use]
    pub fn saved(settings: &Settings) -> Self {
        let custom = settings.get::<String>(CUSTOM).and_then(|text| {
            serde_json::from_str(&text)
                .inspect_err(|_| tracing::warn!("the saved custom theme can't be read"))
                .ok()
        });
        if let Some(custom) = custom {
            return Self::Custom(Box::new(custom));
        }
        let name = settings.get::<String>(NAME);
        let named = name.as_deref().and_then(BuiltIn::named);
        Self::BuiltIn(named.unwrap_or_else(BuiltIn::default_one))
    }

    /// Whether somebody picked a theme on this device. Until then the screens before signing in, and a new account's
    /// welcome, follow the system.
    #[must_use]
    pub fn is_picked(settings: &Settings) -> bool {
        [CUSTOM, NAME]
            .iter()
            .any(|key| settings.get::<String>(key).is_some())
    }

    /// Leaves this device with it.
    ///
    /// # Panics
    /// Never: a theme is plain data.
    pub fn save(&self, settings: &Settings) {
        match self {
            Self::BuiltIn(theme) => {
                settings.set(NAME, &theme.name);
                settings.remove(CUSTOM);
            }
            Self::Custom(theme) => {
                let text = serde_json::to_string(theme).expect("a theme is plain data");
                settings.set(CUSTOM, &text);
            }
        }
    }

    /// The theme of `user`'s account for a device that shows `self`, or `None` to keep it: a custom theme stays on its device,
    /// and a premium one needs premium.
    #[must_use]
    pub fn of_account(&self, user: &User) -> Option<Self> {
        let Self::BuiltIn(shown) = self else {
            return None;
        };
        let theme = BuiltIn::named(&user.theme)?;
        let allowed = user.is_premium || !theme.premium;
        (allowed && theme != *shown).then_some(Self::BuiltIn(theme))
    }

    /// Its colours.
    #[must_use]
    pub fn look(&self) -> Look {
        match self {
            Self::BuiltIn(theme) => Look::from(*theme),
            Self::Custom(theme) => Look::from(&**theme),
        }
    }
}

/// What a screen reader calls a colour to pick: "Orange #ff9800". `colour` is a hex colour; anything else is said as it is.
#[must_use]
pub fn colour_name(colour: &str, words: Words) -> String {
    colour.parse::<Hex>().map_or_else(
        |_| colour.to_owned(),
        |hex| format!("{} {colour}", words.tr(hex.name())),
    )
}

/// The theme's colours as the page's variables.
#[must_use]
pub fn painted(theme: &Theme) -> String {
    format!(":root {{ {} }}", theme.look().css())
}

/// The signed-out screens' colours until a theme is picked: the default one, light or dark as the system is.
#[must_use]
pub fn painted_as_the_system() -> String {
    let [dark, light] = ["gruvbox", "gruvbox_light"]
        .map(|name| BuiltIn::named(name).map_or_else(String::new, |theme| Look::from(theme).css()));
    format!(":root {{ {dark} }} @media (prefers-color-scheme: light) {{ :root {{ {light} }} }}")
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_model_api::User;
    use renar_model_i18n::Lang;
    use renar_model_theme::{BuiltIn, Hex};
    use renar_platform_settings::Settings;

    use crate::Words;

    use super::{CUSTOM, NAME, Theme, colour_name, painted_as_the_system};

    fn built_in(name: &str) -> Theme {
        Theme::BuiltIn(BuiltIn::named(name).expect("a theme"))
    }

    #[test]
    fn a_theme_is_restored_and_a_custom_one_wins() {
        let settings = Settings::default();
        assert_eq!(Theme::saved(&settings), built_in("gruvbox"));
        built_in("nord").save(&settings);
        assert_eq!(Theme::saved(&settings), built_in("nord"));
        let spec = r##"{"id": 1, "name": "Sea", "mode": "dark", "seed_color": "#336699"}"##;
        settings.set(CUSTOM, &spec);
        let custom = Theme::saved(&settings);
        assert!(matches!(&custom, Theme::Custom(theme) if theme.name == "Sea"));
        custom.save(&settings);
        assert_eq!(Theme::saved(&settings), custom);
        settings.set(CUSTOM, &"{damaged");
        assert_eq!(Theme::saved(&settings), built_in("nord"));
        settings.set(NAME, &"gone");
        assert_eq!(Theme::saved(&settings), built_in("gruvbox"));
    }

    #[test]
    fn a_theme_counts_as_picked_from_the_first_one_saved() {
        let settings = Settings::default();
        assert!(!Theme::is_picked(&settings), "the default is nobody's pick");
        built_in("gruvbox").save(&settings);
        assert!(Theme::is_picked(&settings), "not even when it is the same");
        let custom = Settings::default();
        custom.set(CUSTOM, &"{}");
        assert!(Theme::is_picked(&custom));
    }

    #[test]
    fn the_account_s_theme_replaces_only_another_built_in_one_it_may_use() {
        let user = |theme: &str, is_premium| User {
            theme: theme.into(),
            is_premium,
            ..User::default()
        };
        let shown = built_in("gruvbox");
        assert_eq!(
            shown.of_account(&user("nord", true)),
            Some(built_in("nord"))
        );
        assert_eq!(shown.of_account(&user("nord", false)), None);
        assert_eq!(shown.of_account(&user("gruvbox", true)), None);
        assert_eq!(shown.of_account(&user("unknown", true)), None);
        let own =
            serde_json::from_str(r##"{"name": "Sea", "mode": "dark", "seed_color": "#336699"}"##);
        let own = Theme::Custom(Box::new(own.expect("a theme")));
        assert_eq!(own.of_account(&user("nord", true)), None);
    }

    #[component]
    fn Named() -> Element {
        let words = Words::new(use_signal(|| Lang::Galician));
        assert_eq!(colour_name("#ff9800", words), "Laranxa #ff9800");
        assert_eq!(colour_name("no colour", words), "no colour");
        rsx! {}
    }

    #[test]
    fn a_colour_to_pick_is_called_by_its_name_in_the_reader_s_language() {
        VirtualDom::new(Named).rebuild_in_place();
        let table = Lang::Galician.table();
        for colour in (0..=0xff_u8).flat_map(|at| {
            let hue = Hex::of_hue(f64::from(at) * 360.0 / 256.0);
            [hue, Hex([at; 3]), Hex([at, at / 2, 0])]
        }) {
            let name = colour.name();
            assert!(table.iter().any(|(english, _)| *english == name), "{name}");
        }
    }

    #[test]
    fn signed_out_screens_have_both_looks() {
        let css = painted_as_the_system();
        assert!(
            css.contains("--page: #282828") && css.contains("--page: #fbf1c7"),
            "{css}"
        );
    }
}
