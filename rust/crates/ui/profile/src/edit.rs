/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:32.384055
+ Revised: 	2026/12/27 23:47:01.837054
*/

//! Editing the profile: the picture, the name and the address, and the way to delete the account.

mod avatar;
mod change;
mod fields;
mod pending;
mod row;
mod screen;

pub(crate) use change::waits;
pub use screen::EditProfileScreen;
