/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.077243
+ Revised: 	2026/12/28 05:51:23.778781
*/

//! The themes readers built. They live on this device only: no server knows them.

use dioxus::prelude::*;
use renar_model_theme::{BuiltIn, Custom};
use renar_platform_settings::Settings;
use renar_ui_shared::{Theme, Words};

/// The list, as JSON in a text.
const LIST: &str = "renar.custom_themes_list";
/// The last of the app's own themes in use.
const BUILT_IN: &str = "renar.theme";

/// The saved list, the newest first.
fn read(settings: &Settings) -> Result<Vec<Custom>, serde_json::Error> {
    let text = settings.get::<String>(LIST).filter(|text| !text.is_empty());
    text.map_or_else(|| Ok(Vec::new()), |text| serde_json::from_str(&text))
}

/// Every theme built, the newest first; `None` when the list can't be read.
pub fn themes(settings: &Settings) -> Option<Vec<Custom>> {
    let themes = read(settings);
    themes
        .inspect_err(|error| tracing::warn!(%error, "the list of custom themes can't be read"))
        .ok()
}

/// The theme numbered `id`.
pub fn theme(settings: &Settings, id: i64) -> Option<Custom> {
    let themes = themes(settings)?;
    themes.into_iter().find(|theme| theme.id == Some(id))
}

fn write(settings: &Settings, themes: &[Custom]) -> Result<(), serde_json::Error> {
    settings.set(LIST, &serde_json::to_string(themes)?);
    Ok(())
}

/// What `theme` is called on screen: one that was taken in may have no name.
pub fn name_of(theme: &Custom, words: Words) -> String {
    let name = theme.name.trim();
    if name.is_empty() {
        words.tr("Untitled theme").to_owned()
    } else {
        name.to_owned()
    }
}

/// Keeps `theme`: in the place of the one with its number, or first in the list with a new number.
///
/// # Errors
/// When the list can't be read: writing it then would lose every theme in it.
pub fn keep(settings: &Settings, theme: Custom) -> Result<Custom, serde_json::Error> {
    let mut themes = read(settings)?;
    let theme = if theme.id.is_some() {
        for kept in themes.iter_mut().filter(|kept| kept.id == theme.id) {
            kept.clone_from(&theme);
        }
        theme
    } else {
        let last = themes.iter().filter_map(|theme| theme.id).max();
        let new = Custom {
            id: Some(last.unwrap_or(0) + 1),
            ..theme
        };
        themes.insert(0, new.clone());
        new
    };
    write(settings, &themes)?;
    Ok(theme)
}

/// Deletes the theme numbered `id`.
///
/// # Errors
/// As [`keep`].
pub fn delete(settings: &Settings, id: i64) -> Result<(), serde_json::Error> {
    let mut themes = read(settings)?;
    themes.retain(|theme| theme.id != Some(id));
    write(settings, &themes)
}

/// Paints the app with `theme`, now and from now on.
pub fn apply(theme: Theme) {
    theme.save(&consume_context::<Settings>());
    consume_context::<Signal<Theme>>().set(theme);
}

/// Returns to the last of the app's own themes in use.
pub fn switch_back() {
    let name = consume_context::<Settings>().get::<String>(BUILT_IN);
    let theme = name.as_deref().and_then(BuiltIn::named);
    apply(Theme::BuiltIn(theme.unwrap_or_else(BuiltIn::default_one)));
}

/// The custom theme in use; the caller is redrawn when it changes.
pub fn use_active() -> Option<Custom> {
    match &*use_context::<Signal<Theme>>().read() {
        Theme::BuiltIn(_) => None,
        Theme::Custom(theme) => Some((**theme).clone()),
    }
}

#[cfg(test)]
mod tests {
    use renar_model_theme::{Custom, Mode};
    use renar_platform_settings::Settings;

    use dioxus::prelude::*;
    use renar_ui_shared::Words;
    use renar_ui_shared::testing::use_app;

    use super::{LIST, delete, keep, name_of, theme, themes};

    fn new(name: &str) -> Custom {
        Custom {
            id: None,
            name: name.into(),
            mode: Mode::Dark,
            seed_color: "#336699".into(),
            theme_colors: [].into(),
            accents: [].into(),
        }
    }

    fn names(settings: &Settings) -> Vec<String> {
        let themes = themes(settings).expect("a list");
        themes.into_iter().map(|theme| theme.name).collect()
    }

    #[test]
    fn a_theme_taken_in_without_a_name_is_called_something() {
        fn app() -> Element {
            use_app();
            rsx! {}
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        dom.in_scope(ScopeId::APP, || {
            let words = consume_context::<Words>();
            assert_eq!(name_of(&new("  "), words), "Untitled theme");
            assert_eq!(name_of(&new("Sea"), words), "Sea");
        });
    }

    #[test]
    fn a_new_theme_comes_first_and_an_edited_one_keeps_its_place() {
        let settings = Settings::default();
        let sea = keep(&settings, new("Sea")).expect("kept");
        let sand = keep(&settings, new("Sand")).expect("kept");
        assert_eq!((sea.id, sand.id), (Some(1), Some(2)));
        assert_eq!(names(&settings), ["Sand", "Sea"]);
        let edited = Custom {
            name: "Deep sea".into(),
            ..sea
        };
        keep(&settings, edited).expect("kept");
        assert_eq!(names(&settings), ["Sand", "Deep sea"]);
        assert_eq!(
            theme(&settings, 1).map(|theme| theme.name).as_deref(),
            Some("Deep sea")
        );
        delete(&settings, 2).expect("deleted");
        assert_eq!(names(&settings), ["Deep sea"]);
    }

    #[test]
    fn a_list_that_can_t_be_read_is_never_written_over() {
        let settings = Settings::default();
        settings.set(LIST, &"[damaged");
        assert!(keep(&settings, new("Sea")).is_err());
        assert!(delete(&settings, 1).is_err());
        assert_eq!(settings.get::<String>(LIST).as_deref(), Some("[damaged"));
        assert_eq!(
            themes(&settings),
            None,
            "the reader is told, not shown an empty list"
        );
    }
}
