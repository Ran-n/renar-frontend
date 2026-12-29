/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/29 20:30:04.040543
+ Revised: 	2026/12/29 20:30:04.040543
*/

//! The clock and the timers. A browser has neither tokio's timers nor the standard library's clock, which compile there
//! and then end the app, so every wait and every "now" comes from here.

#[cfg(not(target_family = "wasm"))]
mod native {
    pub use std::time::{Instant, SystemTime, UNIX_EPOCH};
    /// The clock the timers go by, which a test can stop.
    pub use tokio::time::Instant as TimerInstant;
    pub use tokio::time::{sleep, timeout};
}
#[cfg(not(target_family = "wasm"))]
pub use native::*;

#[cfg(target_family = "wasm")]
mod web;
#[cfg(target_family = "wasm")]
pub use web::*;
