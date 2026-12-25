/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:11.041739
+ Revised: 	2026/12/25 14:19:33.298411
*/

//! Renar's Rust test version: sign-in, Library and one title page, to time against the Flet app (BACKLOG B69).

#![cfg_attr(all(windows, not(debug_assertions)), windows_subsystem = "windows")]

#[cfg(all(feature = "desktop", not(feature = "mobile")))]
mod icon;
mod launch;
mod root;
#[cfg(all(feature = "desktop", not(feature = "mobile")))]
mod window;

fn main() {
    // an update for all users runs this program again as an administrator: it starts the setup and opens nothing
    #[cfg(windows)]
    {
        use renar_platform_update::install::windows::{answer_as_helper, mark_as_running};
        if let Some(code) = answer_as_helper(std::env::args_os().skip(1)) {
            std::process::exit(code);
        }
        mark_as_running();
    }
    tracing::info!(version = env!("CARGO_PKG_VERSION"), "starting");
    launch::launch(root::Root);
}
