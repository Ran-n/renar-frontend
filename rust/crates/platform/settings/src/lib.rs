/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:38:05.479391
+ Revised: 	2026/12/24 23:38:05.479391
*/

//! What the app remembers on this device: the theme, the language, each screen's filters. Nothing secret, and nothing the
//! server keeps. The keys are the Flet app's, whose own file is read once, the first time this version opens.

mod flet;
mod places;
mod store;

pub use places::{cache_folder, data_folder};
pub use store::Settings;
