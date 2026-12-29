/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:32.384055
+ Revised: 	2026/12/29 09:25:36.715353
*/

//! Editing the profile: the picture, the name and the address, and the way to delete the account.

mod avatar;
mod change;
mod fields;
mod pending;
mod proof;
mod row;
mod screen;

pub(crate) use change::waits;
pub use screen::EditProfileScreen;
