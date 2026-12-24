/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:32:07.850435
+ Revised: 	2026/12/24 23:00:20.404546
*/

//! The bridge to the running Android activity: `with_activity` hands a closure the JNI environment and the activity, so
//! callers never touch raw pointers, and `request` waits for what the person answers later. Empty on other platforms.

#[cfg(target_os = "android")]
mod bridge;
#[cfg(target_os = "android")]
mod request;

#[cfg(target_os = "android")]
pub use bridge::{JniError, with_activity};
#[cfg(target_os = "android")]
pub use request::{Answer, request};
