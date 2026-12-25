/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:26.769409
+ Revised: 	2026/12/25 02:50:26.769409
*/

//! Where the name comes from.

use dioxus::prelude::*;
use renar_ui_shared::use_words;

use crate::parts::{Chapter, Pair};

const ABOUT: &str = r#"Where "Renar" comes from, and how it's said."#;
const MEANING: &str = r#""Renar" is built from ren — journey, the course of a life — and -ar — vessel, the thing that holds and endures."#;
const VESSEL: &str = r#"A Latin suffix still alive in Galician, the one in pomar (orchard, "place of apples") and fogar (hearth, "place of fire"): a small ending that turns a thing into the place where it gathers and stays."#;

/// What "Renar" is made of, and how it is said.
#[component]
pub fn Name() -> Element {
    let words = use_words();
    rsx! {
        Chapter { title: words.tr("The name"), about: words.tr(ABOUT),
            p { {words.tr(MEANING)} }
            p { {words.tr("It names two things at once: the journey itself — the continuous thread of a life, every book, film, city and encounter along it — and the vessel that keeps it, the record without which the journey would leave no trace.")} }
            hr {}
            h3 { {words.tr("Etymology")} }
            Pair { title: words.tr("ren — journey"), text: words.tr("From a root for flowing and running its course, the same one behind old Celtic river names such as the Rhine (Gaulish Rēnos): a life, like a current, moves on and doesn't repeat itself.") }
            Pair { title: words.tr("-ar — vessel"), text: words.tr(VESSEL) }
            hr {}
            Pair { title: words.tr("Pronunciation"), text: words.tr("REN-ar — /ˈre.nar/, with a rolled r, as in Galician.") }
            hr {}
            p { class: "about-aside", {words.tr("Renar isn't an attested historical word. It's built to sound like one — inspired by the phonology of ancient Gallaecian and Proto-Celtic, the same way many enduring names are: a coherent invented history, not a claim to authenticity.")} }
        }
    }
}
