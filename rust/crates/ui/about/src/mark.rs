/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:26.733420
+ Revised: 	2026/12/25 15:42:57.028967
*/

//! What the mark means, and its colours.

use dioxus::prelude::*;
use renar_model_theme::Mode;
use renar_ui_profile::mode_of;
use renar_ui_shared::{Theme, use_words};

use crate::living::LivingMark;
use crate::parts::{Chapter, Pair};

/// The grounds the mark's two drawings were made for, the same in every theme, and which drawing goes on each.
const ON_DARK: &str = "background: #17191a; --mark-on-light: none; --mark-on-dark: inline;";
const ON_LIGHT: &str = "background: #edebe4; --mark-on-light: inline; --mark-on-dark: none;";

/// A colour of the mark on a light page and on a dark one.
type Ink = (&'static str, &'static str);
const SLATE: Ink = ("#26282a", "#e9e5da");
const PATINA: Ink = ("#3f6c5f", "#6fa391");
const BRONZE: Ink = ("#a67a4f", "#c99b6c");
const STONE: Ink = ("#edebe4", "#17191a");

/// The mark's meaning and its palette.
#[component]
pub fn Mark() -> Element {
    let words = use_words();
    rsx! {
        Chapter { title: words.tr("The mark & the palette"), about: words.tr("The spiral's meaning, and the colors it's drawn in."),
            h3 { {words.tr("The mark")} }
            p { {words.tr("Every life shares the same few things: a point where it starts, a line, and two rings around them. Everything else is personal: where the point sits, how big the circle is, how far apart the rings are, how thick the line runs and which way it goes. This mark is one life drawn that way.")} }
            div { class: "about-grounds",
                Ground { ground: ON_DARK, caption: words.tr("On dark") }
                Ground { ground: ON_LIGHT, caption: words.tr("On light") }
            }
            Pair { title: words.tr("The point — the start"), text: words.tr("You, at birth. It's also the vessel: it goes with you and carries your record, whether that's an app, a diary or only memory. It can sit at the centre or nearer one edge, so some roads ahead are longer than others.") }
            Pair { title: words.tr("The line — ren"), text: words.tr("Your life. It thins as it goes, like a crayon wearing down, because time is being spent; how thick it starts and how fast it thins differ for everyone. Some lines run straight from start to end; others loop and spiral, living more in the same time. The finished line is the renar: the log of a life.") }
            Pair { title: words.tr("The rings — the end"), text: words.tr("Reaching the inner ring is when the end is marked. The gap after it is extra time, like stoppage time in a match: some lives end right at the first ring, others get a few more minutes, but every line ends before the second. Past it lies the otherworld.") }
            hr {}
            p { class: "about-aside", {words.tr("The spiral and its ring take their shape from the cup-and-ring carvings left across Atlantic Galicia in the Bronze Age, and from the old tradition of giving a seal or coin die a fixed boundary to live inside.")} }
            p { class: "about-aside", {words.tr("The rings are the threshold of the otherworld of Celtic and Galician lore, which the dead reach by a crossing, much as Charon ferried them in Greek myth. Galicia still says that whoever doesn't go to San Andrés de Teixido alive goes there dead.")} }
            hr {}
            Palette {}
        }
    }
}

#[component]
fn Ground(ground: &'static str, caption: &'static str) -> Element {
    rsx! {
        figure {
            div { class: "about-ground", style: ground, LivingMark { size: 132 } }
            figcaption { {caption} }
        }
    }
}

#[component]
fn Palette() -> Element {
    let words = use_words();
    rsx! {
        h3 { {words.tr("The palette")} }
        p { {words.tr("Granite and weathered bronze rather than terracotta and cream — colors worn by permanence, not warmed by nostalgia.")} }
        div {
            Colour { ink: SLATE, name: words.tr("Slate ink"), about: words.tr("The mark and the type.") }
            Colour { ink: PATINA, name: words.tr("Patina"), about: words.tr("The single accent color, used once per view.") }
            Colour { ink: BRONZE, name: words.tr("Bronze"), about: words.tr("Reserved for the point where the line starts.") }
            Colour { ink: STONE, name: words.tr("Stone"), about: words.tr("The ground the mark rests on.") }
        }
    }
}

#[component]
fn Colour(ink: Ink, name: &'static str, about: &'static str) -> Element {
    let theme = use_context::<Signal<Theme>>();
    let colour = match mode_of(&theme.read()) {
        Mode::Light => ink.0,
        Mode::Dark => ink.1,
    };
    rsx! {
        div { class: "about-colour",
            i { style: "background-color: {colour};" }
            span {
                strong { {name} }
                small { {about} }
            }
        }
    }
}
