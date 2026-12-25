/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.234392
+ Revised: 	2026/12/25 02:50:28.234392
*/

//! The reader's data in and out of Renar: importing a library from a file, and taking a copy of everything.

mod export;
mod import;
mod parts;
mod patience;

pub use export::ExportScreen;
pub use import::ImportScreen;

/// What these screens look like.
pub const STYLES: &str = include_str!("styles.css");
