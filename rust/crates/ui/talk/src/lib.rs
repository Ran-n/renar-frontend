/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.193634
+ Revised: 	2026/12/27 23:47:06.081406
*/

//! What readers say and think of a title: comments, reviews and ratings, and reporting or blocking somebody.

mod ask;
mod author;
mod block;
mod comments;
mod failure;
mod home;
mod identity;
mod ratings;
mod reactions;
mod report;
mod reviews;
mod share;
mod small;
mod tint;

pub use block::BlockDialog;
pub use comments::Comments;
pub use failure::{Failure, is_over};
pub use home::{Home, Job, save_entry, see_through, use_home};
pub use ratings::{Given, Mine, RatingArc, RatingDialog, RatingHistory, Ratings, rating_label};
pub use report::{ReportDialog, Reported};
pub use reviews::Reviews;
pub use share::{Said, ShareCard, Sharer};

/// The styles of this crate's parts.
pub const STYLES: &str = include_str!("styles.css");
