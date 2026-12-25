/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 00:06:39.243938
+ Revised: 	2026/12/26 00:30:49.167125
*/

//! The catalog: every film, series and book there is, by its Renar id.

use renar_model_api::{
    Adaptation, Artwork, CatalogKind, Credits, Details, Edition, Episode, Found, IsbnLookup, Kind,
};
use renar_model_i18n::Lang;

use crate::{Api, ApiError, EpisodeRef};

/// Which of a title's pictures.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ArtworkKind {
    /// The upright one.
    Poster,
    /// The wide one.
    Backdrop,
}

impl Api {
    /// The titles of a kind that match `text`.
    pub async fn search(&self, text: &str, kind: Kind, lang: Lang) -> Result<Vec<Found>, ApiError> {
        let call = self.titles("/catalog/search", kind, lang);
        call.with("q", text).answer().await
    }

    /// What people watch or read this week.
    pub async fn trending(&self, kind: Kind, lang: Lang) -> Result<Vec<Found>, ApiError> {
        self.titles("/catalog/trending", kind, lang).answer().await
    }

    /// What people have watched or read most.
    pub async fn popular(&self, kind: Kind, lang: Lang) -> Result<Vec<Found>, ApiError> {
        self.titles("/catalog/popular", kind, lang).answer().await
    }

    fn titles(&self, path: &str, kind: Kind, lang: Lang) -> crate::call::Call<'_> {
        self.get(path)
            .with("type", CatalogKind::from(kind).wire())
            .with("language", lang.server_code())
    }

    /// What the catalog knows of a title.
    pub async fn details(&self, title: i64, lang: Lang) -> Result<Details, ApiError> {
        let call = self.get(&format!("/catalog/{title}"));
        call.with("language", lang.server_code()).answer().await
    }

    /// A title's cast and crew.
    pub async fn credits(&self, title: i64) -> Result<Credits, ApiError> {
        let call = self.get(&format!("/catalog/{title}/credits"));
        call.answer().await
    }

    /// A season's episodes.
    pub async fn season(
        &self,
        title: i64,
        season: i32,
        lang: Lang,
    ) -> Result<Vec<Episode>, ApiError> {
        let call = self.get(&format!("/catalog/{title}/seasons/{season}"));
        call.with("language", lang.server_code()).answer().await
    }

    /// The other pictures a title has.
    pub async fn artwork(&self, title: i64, kind: ArtworkKind) -> Result<Vec<Artwork>, ApiError> {
        let kind = match kind {
            ArtworkKind::Poster => "poster",
            ArtworkKind::Backdrop => "backdrop",
        };
        let call = self.get(&format!("/catalog/{title}/artwork"));
        call.with("kind", kind).answer().await
    }

    /// The other pictures an episode has; `of.of` is the title's id here.
    pub async fn episode_artwork(&self, of: EpisodeRef) -> Result<Vec<Artwork>, ApiError> {
        let EpisodeRef {
            of: title,
            season,
            episode,
        } = of;
        let path = format!("/catalog/{title}/seasons/{season}/episodes/{episode}/stills");
        self.get(&path).answer().await
    }

    /// Fifty of a book's editions from `from`; fewer are the last.
    pub async fn editions(
        &self,
        title: i64,
        lang: Lang,
        from: usize,
    ) -> Result<Vec<Edition>, ApiError> {
        let call = self.get(&format!("/catalog/{title}/editions"));
        let call = call
            .with("language", lang.server_code())
            .with("offset", from);
        call.answer().await
    }

    /// The book an ISBN is on.
    pub async fn isbn(&self, isbn: &str, lang: Lang) -> Result<IsbnLookup, ApiError> {
        let digits: String = isbn.chars().filter(char::is_ascii_alphanumeric).collect();
        let call = self.get(&format!("/catalog/isbn/{digits}"));
        call.with("language", lang.server_code()).answer().await
    }

    /// The screen versions of a book, or the books a film or series comes from.
    pub async fn adaptations(&self, title: i64) -> Result<Vec<Adaptation>, ApiError> {
        let call = self.get(&format!("/catalog/{title}/adaptations"));
        call.answer().await
    }
}
