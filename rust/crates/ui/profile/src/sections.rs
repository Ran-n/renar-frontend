/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:34.339598
+ Revised: 	2026/12/25 02:50:34.339598
*/

//! The profile's groups of settings, each row in the order readers know.

mod about;
mod account;
mod appearance;
mod others;

pub use about::AboutTiles;
pub use account::AccountTiles;
pub use appearance::AppearanceTiles;
pub use others::{OtherTiles, SessionTile};
