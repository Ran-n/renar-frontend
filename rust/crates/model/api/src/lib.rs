/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:11.263685
+ Revised: 	2026/12/27 16:14:50.551791
*/

//! What the app and the server send each other, and the rules the screens draw it by. No screens and no network here.

mod entry;
mod progress;
mod streak;
mod title;
mod wire;

pub use progress::{Progress, Seen, Standing};
pub use streak::{StreakDay, StreakHistory};
pub use wire::*;
