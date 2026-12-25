/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:13.635966
+ Revised: 	2026/12/25 01:41:27.674041
*/

//! What every screen shares: the look, the icons, pictures, and where the reader is.

mod icon;
mod nav;
mod picture;
mod theme;
mod words;

pub use icon::{Icon, IconButton, Symbol};
pub use nav::{Layer, Nav, Screen, Trail};
pub use picture::{PICTURES, Picture, symbol_of};
pub use theme::{Theme, painted, painted_as_the_system};
pub use words::{Words, use_words};

/// The one stylesheet, put into the page before its first frame.
pub const STYLES: &str = include_str!("styles.css");
/// Renar's mark.
pub const MARK: &str = include_str!("mark.svg");
