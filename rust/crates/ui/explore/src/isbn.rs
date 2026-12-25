/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.721100
+ Revised: 	2026/12/25 02:50:28.721100
*/

//! A book by its ISBN, typed or read by the camera.
//!
//! The field and what came of it are one panel ([`IsbnEntry`]) that any screen can draw; its state ([`Isbn`]) lives with
//! the screen, so what was typed is still there when the panel is hidden and shown again.

mod entry;
mod rules;
mod state;

pub use entry::IsbnEntry;
pub use state::{FoundBook, Isbn, use_isbn};
