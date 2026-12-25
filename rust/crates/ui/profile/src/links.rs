/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:32.965653
+ Revised: 	2026/12/25 02:50:32.965653
*/

//! Who makes Renar, and how to reach them.

/// The author's name.
pub const AUTHOR: &str = "Ran#";
/// The author's address.
pub const AUTHOR_EMAIL: &str = "ran.hash@proton.me";
/// The site of the group Renar belongs to.
pub const BREREN: &str = "https://breren.com";
/// The same, as it is shown.
pub const BREREN_SITE: &str = "breren.com";
/// This version of the app.
pub const VERSION: &str = env!("CARGO_PKG_VERSION");

/// Writes to the author.
pub fn to_author() -> String {
    format!("mailto:{AUTHOR_EMAIL}")
}

/// Writes to the author about a problem with this version.
pub fn about_a_problem() -> String {
    format!("mailto:{AUTHOR_EMAIL}?subject=Renar%20{VERSION}%20problem")
}
