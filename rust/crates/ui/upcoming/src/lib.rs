/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.397034
+ Revised: 	2026/12/25 14:19:39.107806
*/

//! Upcoming: the next episodes and premieres of what is in the library, how long until each, and what came out lately
//! for whoever scrolls back.

mod controls;
mod countdown;
mod day;
mod episode;
mod filters;
mod history;
mod list;
mod load;
mod page;
mod row;
mod store;

use dioxus::prelude::*;
use renar_ui_shared::{HomeButton, use_words};

use controls::{Chips, Tabs};
pub use countdown::{Pill, Pills, use_pills};
pub use day::written;
pub use episode::{Style, episode_label};
use list::Body;
use store::use_upcoming;

/// The screen's own rules, after the shared ones.
pub const STYLES: &str = include_str!("styles.css");

/// The Upcoming screen, without the tab bar under it.
#[component]
pub fn UpcomingScreen() -> Element {
    let words = use_words();
    use_upcoming();
    rsx! {
        header { class: "bar",
            HomeButton {}
            h1 { {words.tr("Upcoming")} }
        }
        Tabs {}
        Chips {}
        Body {}
    }
}
