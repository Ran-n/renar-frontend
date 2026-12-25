/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:29.418087
+ Revised: 	2026/12/25 02:50:29.418087
*/

//! Home: what the reader is in the middle of, and the two settings that change how it looks.
//!
//! The words, dates and colours other screens share with it are in [`wording`], [`episode_label`], [`progress`] and
//! [`colours`]; marking the next episode, which the library's menu does too, is in [`next_episode`].

mod book_card;
pub mod colours;
pub mod episode_label;
mod hero;
mod indicator;
mod item;
mod merge;
pub mod newest;
pub mod next_episode;
mod pages;
pub mod progress;
mod reading;
mod row;
mod screen;
mod session;
mod settings;
mod store;
#[cfg(test)]
mod testing;
pub mod wording;

pub use screen::HomeScreen;
pub use settings::label_screen::EpisodeLabelStyleScreen;
pub use settings::picker::ColourPicker;
pub use settings::style_screen::HomeProgressStyleScreen;

/// This crate's part of the stylesheet.
pub const STYLES: &str = include_str!("styles.css");
