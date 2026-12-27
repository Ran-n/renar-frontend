/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:10.508367
+ Revised: 	2026/12/25 02:17:10.508367
*/

//! What protects an account and what ends it: its authenticator, its password, and deleting it.

mod authenticator;
mod deletion;
mod password;
mod pending;
mod sending;

pub use authenticator::SecurityScreen;
pub use deletion::DeleteAccount;
pub use password::ChangePassword;
pub use pending::DeletionPending;

/// These screens' own rules, on top of the shared ones.
pub const STYLES: &str = include_str!("styles.css");
