/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:36.498638
+ Revised: 	2026/12/27 15:59:11.417089
*/

//! The badges somebody earned by watching: their words and drawings, the shelf on a profile, the screen with all of them, one up
//! close, and the card that celebrates a new one.

mod art;
mod card;
mod detail;
mod held;
mod kinds;
mod queue;
mod screen;
mod shelf;
mod words;

pub use card::BadgeCardScreen;
pub use detail::BadgeScreen;
pub use queue::{BadgeCards, BadgeQueue};
pub use screen::BadgesScreen;
pub use shelf::BadgeShelf;
