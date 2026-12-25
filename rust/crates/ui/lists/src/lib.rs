/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:31.895293
+ Revised: 	2026/12/25 02:50:31.895293
*/

//! The reader's own lists of titles: all of them, what is on one, and the dialog that puts a title on one.

mod detail;
mod items;
mod naming;
mod overview;
mod parts;
mod picker;
mod saving;
mod store;

pub use detail::ListScreen;
pub use overview::ListsScreen;
pub use parts::{Failure, MenuItem, Tail, TailRow, is_near_the_end};
pub use picker::AddToList;
pub use saving::is_over;

/// The lists' part of the stylesheet, and that of the pieces they share with the Library.
pub const STYLES: &str = include_str!("styles.css");
