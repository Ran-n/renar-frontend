/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.287708
+ Revised: 	2026/12/25 02:50:44.287708
*/

//! Ratings drawn small: one source's score, and the reader's own on its button.

use dioxus::prelude::*;
use renar_ui_shared::MARK;

use super::scale::{Arc, shown};

const SCORE: Arc = Arc {
    middle: (30.0, 29.0),
    radius: 23.0,
};
const OWN: Arc = Arc {
    middle: (19.0, 25.5),
    radius: 13.0,
};

/// Whose score it is.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Source {
    /// All of them together.
    Overall,
    /// Renar's readers.
    Renar,
    /// TMDB.
    Tmdb,
}

impl Source {
    const fn name(self) -> &'static str {
        match self {
            Self::Overall => "x\u{304}",
            Self::Renar => "Renar",
            Self::Tmdb => "TMDB",
        }
    }
}

/// A score over the mark of its source. `hint`, already translated, says more about it.
#[component]
pub fn Score(source: Source, value: i32, hint: Option<String>) -> Element {
    let name = source.name();
    let label = hint.as_ref().map_or_else(
        || format!("{name} {value}"),
        |hint| format!("{name} {value}, {hint}"),
    );
    let value = value.clamp(0, 100);
    rsx! {
        div { class: "talk-score", role: "img", title: hint, aria_label: label,
            svg { width: "60", height: "40", view_box: "0 0 60 40",
                path { class: "talk-track", d: SCORE.path(100), stroke_width: "5" }
                if value > 0 {
                    path { class: "talk-line", d: SCORE.path(value), stroke_width: "5" }
                }
                text { x: "30", y: "32", text_anchor: "middle", "{value}" }
            }
            Of { source }
        }
    }
}

#[component]
fn Of(source: Source) -> Element {
    match source {
        // the sign for an average: an x with a line over it
        Source::Overall => rsx! {
            svg { width: "18", height: "18", view_box: "0 0 100 100",
                path { class: "talk-average", d: "M30 20H70M30 38L70 80M70 38L30 80", stroke_width: "13" }
            }
        },
        Source::Renar => rsx! { span { class: "talk-renar", dangerous_inner_html: MARK } },
        Source::Tmdb => rsx! { span { class: "talk-tmdb", i {} } },
    }
}

/// The reader's own rating as the arc of its button: filled as far as it goes, or an outline when there is none.
#[component]
pub fn RatingArc(rating: Option<i32>) -> Element {
    rsx! {
        svg { class: if rating.is_some() { "talk-arc rated" } else { "talk-arc" }, width: "38", height: "38", view_box: "0 0 38 38",
            "aria-hidden": "true",
            path { class: "talk-track", d: OWN.path(100), stroke_width: "4.5" }
            if let Some(rating) = rating {
                path { class: "talk-line", d: OWN.path(shown(rating)), stroke_width: "4.5" }
            }
        }
    }
}
