/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:26.546494
+ Revised: 	2026/12/25 02:50:26.546494
*/

//! What the name and the mark mean.

use dioxus::prelude::*;
use renar_ui_shared::{IconButton, MARK, Nav, Symbol, use_words};

use crate::living::LivingMark;
use crate::mark::Mark;
use crate::name::Name;

/// The top fades into the bar over the first 90 pixels of scrolling; the page does it by itself, as a scroll tells it.
const FADE: &str = r"
const page = document.getElementById('about-page');
if (page) page.onscroll = () => {
    const gone = Math.max(0, Math.min(1, page.scrollTop / 90));
    page.parentElement.style.setProperty('--about-gone', gone);
};
";

/// About Renar.
#[component]
pub fn AboutScreen() -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    rsx! {
        div { class: "screen",
            header { class: "bar",
                IconButton { symbol: Symbol::Back, label: "Back", onclick: move |_| nav.back() }
                h1 { class: "about-brand",
                    span { dangerous_inner_html: MARK }
                    "Renar"
                }
            }
            main { id: "about-page", class: "page about", onmounted: move |_| {
                let _ = document::eval(FADE);
            },
                div { class: "about-hero",
                    LivingMark { size: 96, draws: true }
                    strong { "Renar" }
                    em { {words.tr("The journey, and the vessel that holds it.")} }
                }
                Name {}
                Mark {}
                p { class: "about-end", {words.tr("ren — journey · -ar — vessel")} }
            }
        }
    }
}
