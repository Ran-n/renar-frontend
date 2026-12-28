/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:21.461124
+ Revised: 	2026/12/28 09:33:17.322596
*/

//! The pictures Renar shares: the card of a title, an episode or a season, the grid of a series' grades, and the card
//! of a comment or a review. Every card is drawn here, from words and picture files it is handed, and comes back as a
//! PNG. Nothing here asks the server or touches the screen, so a card can be drawn on any thread.
//!
//! A card is written in Poppins, and what that lacks with the device's own fonts (`font`).
//!
//! Each kind of card first works out its layout as numbers (`hero`, `grid`, `comment_layout`), then paints it.

mod accents;
mod avatar;
mod badges;
mod canvas;
mod comment;
mod comment_layout;
mod cover;
mod device;
mod draw_text;
mod font;
mod footer;
mod grid;
mod grid_card;
mod hero;
mod hero_paint;
mod icons;
mod kit;
mod legible;
mod letters;
mod marks;
mod measure;
mod num;
mod palette;
mod pen;
mod pixels;
mod rating;
mod shapes;
mod soft;
mod text;
mod title_cards;

pub use badges::Grade;
pub use comment::comment_card;
pub use comment_layout::CommentCard;
pub use grid_card::{GridCard, SeasonGrades, grid_card};
pub use icons::Source;
pub use marks::Badge;
pub use pixels::preview;
pub use rating::{RatingChoice, pick_share_rating};
pub use title_cards::{EpisodeAir, SeasonAir, SeasonCard, TitleCard, season_card, title_card};

/// Whether every word of `name` can be written on a card: by the typeface, or by a font of this device. It may open
/// those, so it works off the screen's thread, as the cards do.
#[must_use]
pub fn writes(name: &str) -> bool {
    font::Fonts::bundled().is_ok_and(|fonts| fonts.writes(name))
}

/// Why a card couldn't be drawn.
#[derive(Debug, Clone, PartialEq, Eq, thiserror::Error)]
pub enum Error {
    /// A weight of the typeface that comes with the app can't be read.
    #[error("a font of the share cards can't be read")]
    Font,
    /// There is no room for the picture.
    #[error("a share card of that size can't be made")]
    Size,
    /// The picture couldn't be written.
    #[error("the share card couldn't be written: {0}")]
    Png(String),
}

/// The pictures behind a title's, a season's or a grid's card, as their files. One that is missing, or that can't be
/// read, gets its drawn stand-in: it never fails the card.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Art {
    /// What fills the card: the title's backdrop, or an episode's still.
    pub backdrop: Option<Vec<u8>>,
    /// The poster.
    pub poster: Option<Vec<u8>>,
}

/// The pictures of a comment's card, as their files.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct CommentArt {
    /// The poster of what was commented on.
    pub poster: Option<Vec<u8>>,
    /// The author's photo; without one their name's first letter is drawn.
    pub avatar: Option<Vec<u8>>,
}

#[cfg(test)]
mod faces;
#[cfg(test)]
mod letter_samples;
#[cfg(test)]
mod pictures;
