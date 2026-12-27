/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:28.887038
+ Revised: 	2026/12/27 20:18:02.701937
*/

//! The update on screen: the banner above every screen ([`UpdateBanner`]), the release notes it opens, and what the
//! profile's version row shows ([`VersionRow`]). The rules are `renar-platform-update`'s; this draws its state.

mod actions;
mod banner;
mod go;
mod notes;
mod row;
mod state;
pub mod wording;

use dioxus::prelude::*;

pub use banner::UpdateBanner;
pub use row::{AutomaticChecks, VersionRow, version_line};
pub use state::{Runs, Updates};

/// The update's styles.
pub const STYLES: &str = include_str!("styles.css");

/// The update, shared with every screen, and its checks started. Call it once, in the app's own component.
pub fn use_updates() -> Updates {
    let updates = use_context_provider(Updates::new);
    use_hook(|| updates.start());
    updates
}
