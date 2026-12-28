/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:32:07.850435
+ Revised: 	2026/12/28 16:33:08.387415
*/

//! The bridge to the running Android activity: `with_activity` hands a closure the JNI environment and the activity, so
//! callers never touch raw pointers, and `request` waits for what the person answers later. Empty on other platforms.

#[cfg(target_os = "android")]
mod bars;
#[cfg(target_os = "android")]
mod bridge;
#[cfg(target_os = "android")]
mod request;

#[cfg(target_os = "android")]
pub use bars::{Bars, paint_bars};
#[cfg(target_os = "android")]
pub use bridge::{JniError, with_activity};
#[cfg(target_os = "android")]
pub use request::request;
