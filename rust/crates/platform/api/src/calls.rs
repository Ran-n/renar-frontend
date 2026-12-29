/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 00:06:38.712337
+ Revised: 	2026/12/29 09:25:36.294749
*/

//! Every request the app makes, by what it is about.

mod account;
mod catalog;
mod files;
mod library;
mod lists;
mod notices;
mod numbers;
mod people;
mod sign_in;
mod talk;
mod watching;

pub use catalog::ArtworkKind;
pub use files::Download;
pub use library::{LibraryFilter, NewPicture, Page, PictureOf, Span};
pub use numbers::{DiaryFilter, UpcomingFilter};
pub use sign_in::{Credentials, Owner, Proof};
pub use talk::{Mark, Order, Post, Thread, TitleRef};
pub use watching::{EpisodeRef, Part, Platforms, Watch, WatchPlace, When};
