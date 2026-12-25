/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:26.621131
+ Revised: 	2026/12/25 02:50:26.621131
*/

//! What Renar is and stands on: its name and mark, where its data comes from, its license and everybody else's.

mod app;
mod legal;
mod license;
mod living;
mod mark;
mod name;
mod notices;
mod packages;
mod parts;

pub use app::AboutScreen;
pub use legal::LegalScreen;
pub use license::LicenseScreen;
pub use packages::LicensesScreen;

/// What these screens look like.
pub const STYLES: &str = include_str!("styles.css");
