/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:36.498638
+ Revised: 	2026/12/25 02:50:36.498638
*/

//! The badges somebody earned by watching: their words and drawings, the shelf on a profile, one up close, and the card
//! that celebrates a new one.

mod art;
mod card;
mod detail;
mod queue;
mod shelf;
mod words;

pub use card::BadgeCardScreen;
pub use detail::BadgeScreen;
pub use queue::{BadgeCards, BadgeQueue};
pub use shelf::BadgeShelf;
