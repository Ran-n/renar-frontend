/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.375066
+ Revised: 	2026/12/25 02:50:45.375066
*/

//! The app's colours: the themes readers build, the colours premium adds, and premium itself.

mod appearance;
mod builder;
mod list;
mod locked;
mod page;
mod palette;
mod picker;
mod premium;
mod share_code;
mod store;

pub use appearance::AppearanceColorsScreen;
pub use builder::ThemeBuilderScreen;
pub use list::CustomThemesScreen;
pub use premium::PremiumScreen;

/// What these screens look like.
pub const STYLES: &str = include_str!("styles.css");
