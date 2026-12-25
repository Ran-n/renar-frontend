/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.918022
+ Revised: 	2026/12/25 10:20:10.675918
*/

//! Whether the account has premium, and what it gives.

use dioxus::prelude::*;
use renar_model_api::User;
use renar_ui_home::wording::dates::premium_end;
use renar_ui_profile::{Badge, PREMIUM};
use renar_ui_shared::{Icon, IconButton, Symbol, Words, use_words};

use super::Part;

/// What premium gives, each with its icon. Only what the server gives is here: other than the exports, which premium
/// makes faster, all of it is refused to accounts without it.
fn benefits(words: Words) -> [(Symbol, &'static str); 11] {
    [
        (Symbol::Premium, words.tr("Premium badge next to your name")),
        (
            Symbol::Palette,
            words.tr("Custom photo ring & username color"),
        ),
        (Symbol::PaletteOutline, words.tr("Extra app themes")),
        (
            Symbol::Donut,
            words.tr("More Home progress styles & colors"),
        ),
        (Symbol::Numbers, words.tr("More episode label formats")),
        (Symbol::Colours, words.tr("Custom watch-status colors")),
        (
            Symbol::Wallpaper,
            words.tr("Custom profile background image"),
        ),
        (
            Symbol::Image,
            words.tr("Custom posters, backdrops & episode stills"),
        ),
        (Symbol::Trophy, words.tr("Leaderboard rankings")),
        (Symbol::Bolt, words.tr("Priority access to free features")),
        (
            Symbol::Verified,
            words.tr("Verified badge for public figures"),
        ),
    ]
}

/// The account's premium: until when it lasts, or how to get it.
#[component]
pub fn Status(user: User) -> Element {
    let words = use_words();
    let mut open = use_signal(|| false);
    let has = user.is_premium;
    let line = match user.premium_until {
        _ if !has => words.tr("Not active").to_owned(),
        Some(until) => premium_end(until, words.lang()),
        None => words.tr("Premium").to_owned(),
    };
    rsx! {
        Part { label: "Premium",
            div { class: "themes-row",
                span { class: (!has).then_some("themes-dimmed"), Badge { art: PREMIUM, size: 22, label: words.tr("Premium") } }
                strong { {line} }
                if has {
                    IconButton { symbol: Symbol::Info, label: "What premium includes", onclick: move |_| open.toggle() }
                }
            }
            if !has || open() {
                Benefits { has }
            }
            if !has {
                p { class: "dim", {words.tr("Ask the server admin to activate premium on your account.")} }
            }
        }
    }
}

#[component]
fn Benefits(has: bool) -> Element {
    let words = use_words();
    let mark = if has { Symbol::Check } else { Symbol::Lock };
    rsx! {
        ul { class: "themes-benefits",
            for (symbol , line) in benefits(words) {
                li { key: "{line}",
                    span { class: "themes-round", Icon { symbol, size: 16 } }
                    span { {line} }
                    i { class: if has { "themes-given" }, Icon { symbol: mark, size: 16 } }
                }
            }
        }
    }
}
