/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:08:46.999121
+ Revised: 	2026/12/27 05:02:07.940152
*/

//! Renar's languages. Every text is keyed by its English wording, so one missing from a table shows in English.
//!
//! The tables in `locales/` and `server_details.rs` are written by `scripts/texts.py` from the Flet app's, which stays
//! their source until this app replaces it; Brazilian Portuguese comes from `scripts/brazilian.json`.

mod genres;
mod lang;
mod locales;
mod server;
mod server_details;

pub use lang::{Lang, fill};
pub use server::server_text;
