/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:32.847700
+ Revised: 	2026/12/25 14:19:36.442997
*/

//! The reader's own profile: who they are, their numbers, and every setting. The other settings' screens (themes, about,
//! import and export) are built from its pieces.

mod account;
mod edit;
mod files;
mod language;
mod license;
mod links;
mod numbers;
mod opened;
mod page_size;
mod person;
mod photo;
mod position;
mod retry;
mod screen;
mod sections;
mod switches;
mod theme_picker;
mod tiles;
mod wording;

pub use account::{refresh, save};
pub use edit::EditProfileScreen;
pub use files::{IMAGES, aside, pick_file, save_file};
pub use license::{LICENSE, License, license};
pub use opened::use_opened;
pub use person::{Avatar, Badge, CrewLine, Face, Header, PREMIUM, Username, Verified, mode_of};
pub use photo::Photo;
pub use position::{Behind, PositionPhoto};
pub use retry::Retry;
pub use screen::ProfileScreen;
pub use switches::own_rating;
pub use tiles::{Lead, Section, SwitchRow, Tile};
pub use wording::watch_time;

/// What these screens look like.
pub const STYLES: &str = include_str!("styles.css");
