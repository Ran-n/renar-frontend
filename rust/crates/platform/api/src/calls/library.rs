/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 00:06:39.445057
+ Revised: 	2026/12/28 12:19:20.867648
*/

//! The reader's library: its entries, their own pictures, and what everyone gives a title.

use std::collections::BTreeMap;

use renar_model_api::{
    CustomPosterSet, Entry, EntryChange, EpisodeRating, EpisodeStill, Kind, MediaKey, NewEntry,
    Ratings, Status,
};
use renar_model_i18n::Lang;
use reqwest::Method;
use serde_json::json;

use crate::call::found;
use crate::{Api, ApiError, EpisodeRef, TitleRef};

/// What the Library shows.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct LibraryFilter {
    /// Only this kind.
    pub kind: Option<Kind>,
    /// Only this status.
    pub status: Option<Status>,
    /// Only titles matching this.
    pub search: String,
    /// Only favourites.
    pub favorites: bool,
    /// What was watched last comes first, in place of the server's own order.
    pub last_watched_first: bool,
}

/// Which part of a list to ask for.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Span {
    /// How many come before it.
    pub from: usize,
    /// At most this many.
    pub size: usize,
}

/// Some of a list, and whether there is more after it.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Page<T> {
    /// What came.
    pub rows: Vec<T>,
    /// Whether to ask for the next page.
    pub more: bool,
}

/// What a picture of the reader's own replaces, by the entry's id.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PictureOf {
    /// The entry's poster.
    Poster(i64),
    /// The entry's backdrop.
    Backdrop(i64),
}

/// A picture of the reader's own.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum NewPicture {
    /// The file, in base 64.
    File(String),
    /// One of the title's other pictures, by its `artwork_id`.
    Artwork(String),
}

impl From<NewPicture> for CustomPosterSet {
    fn from(picture: NewPicture) -> Self {
        match picture {
            NewPicture::File(image) => Self {
                image_b64: Some(image),
                artwork_id: None,
            },
            NewPicture::Artwork(artwork) => Self {
                image_b64: None,
                artwork_id: Some(artwork),
            },
        }
    }
}

impl PictureOf {
    fn path(self) -> String {
        match self {
            Self::Poster(entry) => format!("/media/{entry}/poster"),
            Self::Backdrop(entry) => format!("/media/{entry}/backdrop"),
        }
    }
}

impl EpisodeRef {
    fn still(self) -> String {
        format!("{}/still", self.path())
    }
}

impl Api {
    /// Some entries of the library. The server allows fewer at a time to a free account.
    pub async fn library(
        &self,
        filter: &LibraryFilter,
        lang: Lang,
        span: Span,
    ) -> Result<Page<Entry>, ApiError> {
        let search = filter.search.trim();
        let call = self
            .get("/media")
            .maybe("media_type", filter.kind.map(Kind::wire))
            .maybe("status_filter", filter.status.map(Status::wire))
            .maybe("search", (!search.is_empty()).then_some(search))
            .with("lang", lang.server_code())
            .maybe("favorites_only", filter.favorites.then_some("true"))
            .maybe(
                "order_by",
                filter.last_watched_first.then_some("last_watched"),
            );
        let answer = call.page(span.size, span.from).shared().await?;
        let rows: Vec<Entry> = answer.read()?;
        let allowed = answer.header("x-page-size").and_then(|n| n.parse().ok());
        let more = !rows.is_empty() && rows.len() >= allowed.unwrap_or(span.size);
        Ok(Page { rows, more })
    }

    /// Which titles are in the library, all of them, named in `lang`.
    pub async fn library_keys(&self, lang: Lang) -> Result<Vec<MediaKey>, ApiError> {
        let call = self.get("/media/keys").with("lang", lang.server_code());
        call.answer().await
    }

    /// One entry, fresh.
    pub async fn entry(&self, entry: i64) -> Result<Entry, ApiError> {
        self.get(&format!("/media/{entry}")).answer().await
    }

    /// The reader's entry for a title, or `None` when it isn't in their library.
    pub async fn entry_of(&self, title: i64) -> Result<Option<Entry>, ApiError> {
        let call = self.get(&format!("/media/by-title/{title}"));
        found(call.answer().await)
    }

    /// Adds a title to the library.
    pub async fn add_entry(&self, entry: &NewEntry) -> Result<Entry, ApiError> {
        let call = self.call(Method::POST, "/media").json(entry);
        call.moves_home().answer().await
    }

    /// Changes the entry's fields that are set; `Some(None)` clears one.
    pub async fn change_entry(&self, entry: i64, change: &EntryChange) -> Result<Entry, ApiError> {
        let call = self.call(Method::PATCH, &format!("/media/{entry}"));
        call.json(change).moves_home().answer().await
    }

    /// Takes an entry out of the library, with everything the reader noted on it.
    pub async fn remove_entry(&self, entry: i64) -> Result<(), ApiError> {
        let call = self.call(Method::DELETE, &format!("/media/{entry}"));
        call.moves_home().done().await
    }

    /// Shows a picture of the reader's own on an entry.
    pub async fn set_picture(&self, of: PictureOf, picture: NewPicture) -> Result<Entry, ApiError> {
        let call = self.call(Method::PUT, &of.path());
        let call = call.json(&CustomPosterSet::from(picture));
        call.moves_home().answer().await
    }

    /// Goes back to the title's own picture.
    pub async fn clear_picture(&self, of: PictureOf) -> Result<Entry, ApiError> {
        let call = self.call(Method::DELETE, &of.path());
        call.moves_home().answer().await
    }

    /// Shows a picture of the reader's own on an episode.
    pub async fn set_still(
        &self,
        of: EpisodeRef,
        picture: NewPicture,
    ) -> Result<EpisodeStill, ApiError> {
        let call = self.call(Method::PUT, &of.still());
        call.json(&CustomPosterSet::from(picture)).answer().await
    }

    /// Goes back to the episode's own picture.
    pub async fn clear_still(&self, of: EpisodeRef) -> Result<EpisodeStill, ApiError> {
        self.call(Method::DELETE, &of.still()).answer().await
    }

    /// What Renar's readers give a title.
    pub async fn ratings(&self, title: &TitleRef) -> Result<Ratings, ApiError> {
        title.ask(self.get("/media/ratings")).answer().await
    }

    /// What Renar's readers give each of `titles`, by title id.
    pub async fn ratings_of(&self, titles: &[i64]) -> Result<BTreeMap<String, Ratings>, ApiError> {
        let call = self.call(Method::POST, "/media/ratings/batch");
        let call = call.json(&json!({ "title_ids": titles })).reads();
        call.answer().await
    }

    /// What Renar's readers give an episode; `of.of` is the title's id here.
    pub async fn episode_ratings(&self, of: EpisodeRef) -> Result<Ratings, ApiError> {
        let call = self.get("/media/episode-ratings").with("title_id", of.of);
        let call = call.with("season", of.season).with("episode", of.episode);
        call.answer().await
    }

    /// What Renar's readers give each episode of a series that has a rating.
    pub async fn all_episode_ratings(&self, title: i64) -> Result<Vec<EpisodeRating>, ApiError> {
        let call = self.get("/media/episode-ratings/show");
        call.with("title_id", title).answer().await
    }
}
