/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:07.817810
+ Revised: 	2026/12/29 09:25:36.419204
*/

//! Confirming the account's email address with the code sent to it: right after signing up, when signing in is refused
//! until it is done, and from the reminder of a signed-in reader. The first two have no session, so they prove who they
//! are with the username and password.

mod actions;
mod edit;
mod left;
mod screen;
pub mod stamp;
mod target;

pub use edit::wants_code;
pub use screen::ConfirmEmailScreen;
pub use target::Target;
