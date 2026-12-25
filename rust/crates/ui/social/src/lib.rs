/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:35.166019
+ Revised: 	2026/12/25 02:50:35.166019
*/

//! The other readers: what the ones the reader follows are up to, finding and blocking people, their profiles, and the
//! notifications.
//!
//! The workspace keeps [`Social`] above the screens: the feed shows at once when the reader returns to it.

mod blocked;
mod board;
mod face;
mod feed;
mod find;
mod follow;
mod library;
mod link;
mod notice_text;
mod notices;
mod person;
mod person_row;
mod profile;
mod social;
mod sources;
mod store;
mod wording;

pub use blocked::BlockedScreen;
pub use notices::NotificationsScreen;
pub use profile::UserScreen;
pub use social::SocialScreen;
pub use store::Social;

/// What these screens look like.
pub const STYLES: &str = include_str!("styles.css");
