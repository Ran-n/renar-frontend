/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:48.980033
+ Revised: 	2026/12/27 23:47:11.729420
*/

//! The page of a title and of an episode: what it is, what the reader has done with it, and what others say; and the
//! grades of a series' every episode. The same
//! for every film and series, whether or not it is in the library; a book has its own.

mod activity;
mod asks;
mod banner;
mod bar;
mod check;
mod episode;
mod episodes;
mod facts;
mod given;
mod grades;
mod history;
mod info;
mod load;
mod marks;
mod page;
mod people;
mod pictures;
mod relink;
mod seasons;
mod share;
mod stale;
mod tracking;

use dioxus::prelude::*;
use renar_model_api::Kind;
use renar_ui_book::BookPage;
use renar_ui_shared::Opening;
use renar_ui_talk::Ratings;
use renar_ui_watch::use_here;

pub use episode::EpisodeScreen;
pub use grades::GradesScreen;

use activity::Activity;
use asks::Asked;
use banner::Banner;
use bar::Bar;
use episodes::Episodes;
use grades::OpenGrades;
use info::{Facts, Overview};
use page::{use_page, use_this_page};
use people::{BasedOn, CastAndCrew};
use tracking::Tracking;

/// The styles of these pages.
pub const STYLES: &str = include_str!("styles.css");

/// The page of the title in `opening`: what it holds is drawn at once, and the rest as each answer comes.
#[component]
pub fn TitleScreen(opening: Opening) -> Element {
    let _here = use_here(); // the book's parts ask for it too
    if opening.kind == Kind::Book {
        rsx! { BookPage { opening } }
    } else {
        rsx! { Watchable { opening } }
    }
}

#[component]
fn Watchable(opening: Opening) -> Element {
    let page = use_page(&opening, None);
    use_hook(|| page.load());
    rsx! {
        div { class: "screen",
            Bar {}
            main { class: "page",
                Banner {}
                Facts {}
                Tracking {}
                Scores {}
                OpenGrades {}
                Overview {}
                CastAndCrew {}
                Episodes {}
                BasedOn {}
                Activity {}
            }
        }
        Asked {}
    }
}

#[component]
fn Scores() -> Element {
    let page = use_this_page();
    let entry = page.entry.read().clone();
    rsx! { Ratings { title: page.reference(), entry } }
}
