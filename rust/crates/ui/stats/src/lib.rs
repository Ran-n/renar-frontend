/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:42.802470
+ Revised: 	2026/12/28 05:51:22.492150
*/

//! What the reader's watching adds up to: the statistics, the diary, the ranking and the badges.
//!
//! The workspace keeps [`Numbers`] and [`BadgeQueue`] above the screens, so what was loaded once is shown at once.

mod activity;
mod badges;
mod clock;
mod diary;
mod fresh;
mod genres;
mod list;
mod numbers;
mod overview;
mod paged;
mod pieces;
mod ranking;
mod ratings;
mod score;
mod shows;
mod streak;
mod through;
mod wording;

pub use activity::StatsActivityScreen;
pub use badges::{BadgeCardScreen, BadgeCards, BadgeQueue, BadgeScreen, BadgeShelf, BadgesScreen};
pub use clock::day_of;
pub use diary::DiaryScreen;
pub use fresh::{use_fresh, use_fresh_list};
pub use genres::StatsGenresScreen;
pub use list::{List, Source, use_list};
pub use numbers::Numbers;
pub use overview::StatsScreen;
pub use paged::{Loaded, Scroll, Tail};
pub use pieces::{Failure, Page, own_key};
pub use ranking::RankingScreen;
pub use ratings::StatsRatingsScreen;
pub use score::{Arc, Chip};
pub use shows::StatsShowsScreen;
pub use streak::StreakCalendarScreen;
pub use through::see_through;
pub use wording::watch_time;

/// What these screens look like.
pub const STYLES: &str = include_str!("styles.css");
