/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:13.635966
+ Revised: 	2026/12/24 23:00:19.006214
*/

//! What every screen shares: the look, the icons, pictures, and where the reader is.

mod icon;
mod nav;
mod picture;

pub use icon::{Icon, IconButton, Symbol};
pub use nav::{Layer, Nav, Screen, Trail};
pub use picture::{Picture, symbol_of};

/// The one stylesheet, put into the page before its first frame.
pub const STYLES: &str = include_str!("styles.css");
/// Renar's mark.
pub const MARK: &str = include_str!("mark.svg");
