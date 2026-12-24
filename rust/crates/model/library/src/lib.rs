/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:11.263685
+ Revised: 	2026/12/24 09:41:11.263685
*/

//! What the server answers about a library, and the rules the screens draw it by. No screens and no network here.

mod entry;
mod people;
mod title;

pub use entry::{Entry, Kind, Status};
pub use people::{Comment, Person, User};
pub use title::{Credits, Details, Episode, Ratings, Season, Watched, WatchedEpisode};
