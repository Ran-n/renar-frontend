/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:34.459071
+ Revised: 	2026/12/25 02:50:34.459071
*/

//! How the app looks and speaks.

use dioxus::prelude::*;
use renar_model_api::User;
use renar_ui_home::episode_label::EpisodeStyle;
use renar_ui_home::progress::ProgressStyle;
use renar_ui_shared::{Nav, Screen, Symbol, use_words};

use crate::language::LanguageTile;
use crate::page_size::PageSizeTile;
use crate::switches::{AccountSwitch, Choice, OwnRatingSwitch};
use crate::theme_picker::ThemeTile;
use crate::tiles::{Section, Tile};

/// The rows of the looks.
#[component]
pub fn AppearanceTiles(user: User) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let premium = user.is_premium;
    let without = |line: &'static str| (!premium).then(|| line.to_owned());
    let more_styles = words.tr("Unlock more styles with Premium");
    let progress = without(more_styles)
        .unwrap_or_else(|| words.lang().tr(ProgressStyle::of(&user).label()).to_owned());
    let episode =
        without(more_styles).unwrap_or_else(|| EpisodeStyle::of(&user).write(1, 5, words.lang()));
    rsx! {
        Section { label: "Appearance",
            ThemeTile { user: user.clone() }
            Tile { lead: Symbol::Brush, title: words.tr("Custom themes"),
                about: without(words.tr("Build your own theme with Premium")),
                onclick: move |()| nav.go(Screen::CustomThemes),
            }
            Tile { lead: Symbol::Donut, title: words.tr("Home progress style"), about: progress,
                onclick: move |()| nav.go(Screen::HomeProgressStyle),
            }
            Tile { lead: Symbol::Tune, title: words.tr("Colors & styles"),
                about: without(words.tr("Unlock custom colors with Premium")),
                onclick: move |()| nav.go(Screen::AppearanceColors),
            }
            Tile { lead: Symbol::Numbers, title: words.tr("Episode label"), about: episode,
                onclick: move |()| nav.go(Screen::EpisodeLabelStyle),
            }
            PageSizeTile { user: user.clone() }
            AccountSwitch { choice: Choice::Hero, user: user.clone() }
            AccountSwitch { choice: Choice::OriginalTitles, user: user.clone() }
            OwnRatingSwitch { user: user.id }
            LanguageTile {}
        }
    }
}
