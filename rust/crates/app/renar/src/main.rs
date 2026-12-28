/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:11.041739
+ Revised: 	2026/12/28 04:18:25.839804
*/

//! Renar's program: what it does before its window opens, and which modules it is made of.

#![cfg_attr(all(windows, not(debug_assertions)), windows_subsystem = "windows")]

mod crash;
#[cfg(all(feature = "desktop", not(feature = "mobile")))]
mod icon;
mod launch;
#[cfg(windows)]
mod logging;
mod root;
#[cfg(all(windows, feature = "desktop", not(feature = "mobile")))]
mod web_view;
#[cfg(all(feature = "desktop", not(feature = "mobile")))]
mod window;

fn main() {
    // an update for all users runs this program again as an administrator: it starts the setup and opens nothing
    #[cfg(windows)]
    {
        use renar_platform_update::install::windows::answer_as_helper;
        if let Some(code) = answer_as_helper(std::env::args_os().skip(1)) {
            std::process::exit(code);
        }
        // after the helper: an administrator must write nothing in a person's own folder
        if !cfg!(debug_assertions) {
            logging::start();
        }
    }
    crash::log_each();
    #[cfg(windows)]
    {
        #[cfg(all(feature = "desktop", not(feature = "mobile")))]
        if !renar_platform_update::install::windows::may_open(&launch::title()) {
            tracing::info!("Renar is open already: its window was brought forward");
            return;
        }
        renar_platform_update::install::windows::mark_as_running();
    }
    tracing::info!(version = env!("CARGO_PKG_VERSION"), "starting");
    launch::launch(root::Root);
}
