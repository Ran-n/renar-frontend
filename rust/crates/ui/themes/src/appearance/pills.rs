/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.093478
+ Revised: 	2026/12/25 15:42:57.437949
*/

//! A colour for each countdown.

use dioxus::prelude::*;
use renar_model_api::User;
use renar_model_i18n::fill;
use renar_model_theme::{Hex, readable_in_app};
use renar_ui_home::ColourPicker;
use renar_ui_profile::mode_of;
use renar_ui_shared::{Theme, Words, use_words};

use super::picks::{For, Picks};
use crate::locked::Locked;
use crate::premium::Part;

/// How far an episode is: the server's word, and the theme's colour for it.
const TIERS: [(&str, &str); 4] = [
    ("urgent", "var(--primary)"),
    ("soon", "var(--secondary)"),
    ("later", "var(--on-surface-variant)"),
    ("past", "var(--on-surface-variant)"),
];

/// A countdown of each tier as Upcoming says it, and what the tier is.
fn examples(words: Words) -> [(String, &'static str); 4] {
    let count = |text: &str, n: &str| fill(text, &[("n", n)]);
    [
        (words.tr("TODAY").to_owned(), words.tr("Today")),
        (count(words.tr("{n} DAYS"), "3"), words.tr("This week")),
        (count(words.tr("{n} WKS"), "2"), words.tr("Weeks out")),
        (
            count(words.tr("{n} DAYS AGO"), "2"),
            words.tr("A few days ago"),
        ),
    ]
}

fn names(words: Words) -> [&'static str; 4] {
    [
        words.tr("Today / tomorrow"),
        words.tr("This week"),
        words.tr("Later"),
        words.tr("Past"),
    ]
}

/// Every countdown with its colours, or without premium only as the theme paints it.
#[component]
pub fn Pills(user: User, colours: Vec<String>, picks: Picks) -> Element {
    let words = use_words();
    let has = user.is_premium;
    let current = TIERS.map(|(tier, _)| {
        let colour = picks.colour(For::Countdown(tier), &user);
        colour.filter(|_| has)
    });
    let tiers = TIERS.into_iter().zip(names(words)).zip(current.clone());
    rsx! {
        p { class: "dim",
            {words.tr("Choose a color for each countdown tier on Upcoming — today/tomorrow, this week, later, and past.")}
        }
        Part { label: "Countdown pill",
            Examples { colours: current.to_vec() }
            if has {
                for (((tier , theme) , name) , current) in tiers {
                    ColourPicker { key: "{tier}", name, palette: colours.clone(), current, fallback: theme,
                        onpick: move |colour: Option<String>| picks.pick(For::Countdown(tier), colour),
                    }
                }
            } else {
                Locked { line: words.tr("Custom colors are a Premium feature.") }
            }
        }
    }
}

#[component]
fn Examples(colours: Vec<Option<String>>) -> Element {
    let words = use_words();
    let examples = examples(words).into_iter().zip(TIERS).zip(colours);
    rsx! {
        div { class: "themes-examples",
            for (((text , about) , (tier , theme)) , colour) in examples {
                span { key: "{tier}",
                    Pill { text, colour, theme }
                    small { {about} }
                }
            }
        }
    }
}

/// A countdown as Upcoming draws it: a colour of the reader's is a tint behind a shade of it that reads.
#[component]
fn Pill(text: String, colour: Option<String>, theme: &'static str) -> Element {
    let painted = use_context::<Signal<Theme>>();
    let own = colour.and_then(|colour| colour.parse::<Hex>().ok());
    let shade = own.map(|own| readable_in_app(own, mode_of(&painted.read())));
    let fill = own.map_or_else(|| theme.to_owned(), |own| own.to_string());
    let shade = shade.map_or_else(|| theme.to_owned(), |shade| shade.to_string());
    rsx! {
        b { class: "themes-pill", style: "color: {shade};",
            i { style: "background-color: {fill};" }
            {text}
        }
    }
}
