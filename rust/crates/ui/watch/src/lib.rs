/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.988492
+ Revised: 	2026/12/29 16:29:21.180072
*/

//! When and where something was watched: the date under a watch, the place beside it, and the list of every watch.
//! What a title's page and a book's page both need to write to the server is here too.

mod change;
mod date;
mod dates;
mod events;
mod here;
mod hold;
mod place;
mod tally;

pub use change::{change, complain};
pub use date::WatchDate;
pub use dates::{
    Moment, air_text, day_text, is_future, is_leaked, is_to_come, moment_text, month_text, today,
};
pub use events::WatchEvents;
pub use here::{Here, use_here};
pub use hold::HoldButton;
pub use place::{PlaceMarks, WatchPlace};
pub use renar_platform_api::WatchPlace as Place;
pub use tally::Tally;

/// The styles of this crate's parts.
pub const STYLES: &str = include_str!("styles.css");
