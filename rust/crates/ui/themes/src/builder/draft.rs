/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.263950
+ Revised: 	2026/12/28 16:33:09.095353
*/

//! The theme being built. What isn't saved is there again when its screen is opened the next time.

use std::collections::BTreeMap;

use dioxus::prelude::*;
use renar_model_theme::{Custom, Hex, Mode};
use renar_platform_settings::Settings;
use renar_ui_shared::{Account, Nav, Theme, Toasts, Words, half_done, use_half_done, use_words};

use crate::store::{apply, keep};

/// The colour a new theme starts from.
const SEED: &str = "#7fbbb3";

/// Whose unsaved theme it is, and which; `None` for a new one.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct Which {
    reader: Option<i64>,
    theme: Option<i64>,
}

impl Which {
    fn of(theme: Option<i64>) -> Self {
        let reader = consume_context::<Account>().now().map(|user| user.id);
        Self { reader, theme }
    }
}

/// The theme numbered `theme` is gone, and what was half done of it: its number may be given to another.
pub fn forget(theme: i64) {
    half_done::<Which, Custom>().forget(&Which::of(Some(theme)));
}

/// Every part of it.
#[derive(Clone, Copy, PartialEq)]
pub struct Draft {
    id: Signal<Option<i64>>,
    /// Its name, as typed.
    pub name: Signal<String>,
    /// Dark or light.
    pub mode: Signal<Mode>,
    /// The colour everything comes from.
    pub seed: Signal<String>,
    /// The digits typed for it are no colour, so it is still the one before them.
    pub mistyped: Signal<bool>,
    /// How often it was picked instead of typed.
    pub picks: Signal<u32>,
    /// Material's own colours, where the reader wants another.
    pub roles: Signal<BTreeMap<String, String>>,
    /// The accents, where the reader wants another.
    pub accents: Signal<BTreeMap<String, String>>,
    /// It was to be saved without a name.
    pub unnamed: Signal<bool>,
    /// It is saved: a second press would make a second theme.
    pub saved: Signal<bool>,
    words: Words,
}

/// Starts from `edited`, or from nothing.
pub fn use_draft(edited: Option<Custom>) -> Draft {
    let which = use_hook(|| Which::of(edited.as_ref().and_then(|theme| theme.id)));
    let original = edited.unwrap_or_else(|| Custom {
        id: None,
        name: String::new(),
        mode: Mode::Dark,
        seed_color: SEED.to_owned(),
        theme_colors: BTreeMap::new(),
        accents: BTreeMap::new(),
    });
    let original = Custom {
        name: original.name.trim().to_owned(), // as it is saved
        ..original
    };
    let start = use_hook(|| half_done().get(&which).unwrap_or_else(|| original.clone()));
    let draft = Draft {
        id: use_signal(|| start.id),
        name: use_signal(|| start.name.clone()),
        mode: use_signal(|| start.mode),
        seed: use_signal(|| start.seed_color.clone()),
        mistyped: use_signal(|| false),
        picks: use_signal(|| 0),
        roles: use_signal(|| start.theme_colors.clone()),
        accents: use_signal(|| start.accents.clone()),
        unnamed: use_signal(|| false),
        saved: use_signal(|| false),
        words: use_words(),
    };
    use_half_done(which, original, move || draft.theme());
    draft
}

/// Sets or, with none, takes away the colour called `name`.
pub fn set(mut colours: Signal<BTreeMap<String, String>>, name: &str, colour: Option<String>) {
    let mut colours = colours.write();
    match colour {
        Some(colour) => colours.insert(name.to_owned(), colour),
        None => colours.remove(name),
    };
}

impl Draft {
    /// Whether it isn't one of the list yet.
    pub fn is_new(self) -> bool {
        self.id.peek().is_none()
    }

    /// The theme as it is now; the caller is redrawn when it changes.
    pub fn theme(self) -> Custom {
        Custom {
            id: (self.id)(),
            name: self.name.read().trim().to_owned(),
            mode: (self.mode)(),
            seed_color: (self.seed)(),
            theme_colors: (self.roles)(),
            accents: (self.accents)(),
        }
    }

    /// Takes `colour` as the one everything comes from, in place of whatever is typed.
    pub fn pick_seed(mut self, colour: String) {
        self.seed.set(colour);
        self.mistyped.set(false);
        self.picks += 1;
    }

    /// Saves it and leaves. If it is the theme in use, the app takes its new colours.
    pub fn save(mut self) {
        let theme = self.theme();
        self.unnamed.set(theme.name.is_empty());
        if theme.name.is_empty() || *self.saved.peek() {
            return;
        }
        let toasts = consume_context::<Toasts>();
        if *self.mistyped.peek() || Hex::whole(&theme.seed_color).is_none() {
            return toasts.complain(self.words.tr("Fix the seed color first"));
        }
        let theme = match keep(&consume_context::<Settings>(), theme) {
            Ok(theme) => theme,
            Err(error) => {
                tracing::error!(%error, "a custom theme couldn't be saved");
                return toasts.complain(self.words.tr("Could not save this theme"));
            }
        };
        self.saved.set(true);
        half_done::<Which, Custom>().forget(&Which::of(*self.id.peek()));
        toasts.say(self.words.tr("Theme saved"));
        if is_in_use(&consume_context::<Signal<Theme>>().peek(), &theme) {
            apply(Theme::Custom(Box::new(theme)));
        }
        consume_context::<Nav>().back();
    }
}

fn is_in_use(shown: &Theme, saved: &Custom) -> bool {
    matches!(shown, Theme::Custom(shown) if shown.id.is_some() && shown.id == saved.id)
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_model_theme::{BuiltIn, Custom, Mode};
    use renar_platform_settings::Settings;
    use renar_ui_shared::Theme;
    use renar_ui_shared::testing::use_app;

    use super::{Draft, is_in_use, use_draft};
    use crate::store::themes;

    /// It was saved with the colour from before the digits, and said "Theme saved".
    #[test]
    fn a_theme_isn_t_saved_while_the_digits_of_its_colour_are_wrong() {
        fn app() -> Element {
            use_app();
            use_context_provider(Settings::default);
            use_context_provider(|| Signal::new(Theme::BuiltIn(BuiltIn::default_one())));
            let draft = use_draft(None);
            use_context_provider(|| draft);
            rsx! {}
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        dom.in_scope(ScopeId::APP, || {
            let saved = || {
                themes(&consume_context::<Settings>())
                    .expect("a list")
                    .len()
            };
            let mut draft = consume_context::<Draft>();
            draft.name.set("Sea".into());
            draft.mistyped.set(true);
            draft.save();
            assert_eq!(saved(), 0);
            draft.pick_seed("#336699".into());
            draft.save();
            assert_eq!(saved(), 1);
        });
    }

    #[test]
    fn only_the_theme_in_use_repaints_the_app() {
        let sea = |id| Custom {
            id,
            name: "Sea".into(),
            mode: Mode::Dark,
            seed_color: "#336699".into(),
            theme_colors: [].into(),
            accents: [].into(),
        };
        let shown = Theme::Custom(Box::new(sea(Some(2))));
        assert!(is_in_use(&shown, &sea(Some(2))));
        assert!(!is_in_use(&shown, &sea(Some(1))));
        assert!(!is_in_use(
            &Theme::BuiltIn(BuiltIn::default_one()),
            &sea(Some(2))
        ));
        let old = Theme::Custom(Box::new(sea(None)));
        assert!(!is_in_use(&old, &sea(None)));
    }
}
