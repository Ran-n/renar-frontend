/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:11.041739
+ Revised: 	2026/12/25 01:41:25.396181
*/

//! Renar's Rust test version: sign-in, Library and one title page, to time against the Flet app (BACKLOG B69).

#![cfg_attr(all(windows, not(debug_assertions)), windows_subsystem = "windows")]

mod launch;
mod root;

fn main() {
    tracing::info!(version = env!("CARGO_PKG_VERSION"), "starting");
    launch::launch(root::Root);
}
