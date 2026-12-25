/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.174101
+ Revised: 	2026/12/26 00:30:49.530569
*/

//! What a book's page says of the book itself, from the reader's library and from the catalog.

use renar_model_api::{AuthorIn, Details, Entry, Kind, NewEntry, Status};
use renar_model_i18n::Lang;
use renar_ui_shared::Opening;

/// The lines beside the cover.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Facts {
    /// The book's title.
    pub title: String,
    /// The cover's address: the reader's edition's, when it has one.
    pub cover: Option<String>,
    /// The year it came out.
    pub year: Option<i32>,
    /// Who wrote it, on one line; empty when that isn't known.
    pub authors: String,
    /// How many pages it has.
    pub pages: Option<i32>,
}

fn known(count: Option<i32>) -> Option<i32> {
    count.filter(|&count| count > 0)
}

impl Facts {
    /// What the library knows of the book, or else what the catalog and the screen that opened the page do.
    pub fn new(opening: &Opening, entry: Option<&Entry>, details: Option<&Details>) -> Self {
        entry.map_or_else(|| Self::of_catalog(opening, details), Self::of_entry)
    }

    fn of_entry(entry: &Entry) -> Self {
        let edition = entry.edition.as_ref();
        let names: Vec<_> = entry.authors.iter().map(|author| &*author.name).collect();
        Self {
            title: entry.title.clone(),
            cover: edition
                .and_then(|edition| edition.poster_url.clone())
                .or_else(|| entry.poster_url.clone()),
            year: known(entry.year),
            authors: names.join(", "),
            pages: known(entry.page_count),
        }
    }

    fn of_catalog(opening: &Opening, details: Option<&Details>) -> Self {
        let authors = details
            .map(|details| details.authors.as_slice())
            .unwrap_or_default();
        let names: Vec<_> = authors.iter().map(|author| &*author.name).collect();
        Self {
            title: opening.name.clone(),
            cover: opening
                .poster
                .clone()
                .or_else(|| details.and_then(|details| details.poster_url.clone())),
            year: known(details.and_then(|details| details.year)),
            authors: names.join(", "),
            pages: known(details.and_then(|details| details.page_count)),
        }
    }
}

/// What puts the book in the library. The server looks the book up itself, so this only has to do for when it can't. A
/// book found by its ISBN is added in that edition.
pub fn new_entry(opening: &Opening, details: Option<&Details>, lang: Lang) -> NewEntry {
    let authors = details
        .map(|details| details.authors.as_slice())
        .unwrap_or_default();
    let authors = authors.iter().map(|author| AuthorIn {
        name: author.name.clone(),
    });
    NewEntry {
        media_type: Kind::Book,
        title_id: opening.title_id,
        title: Some(opening.name.clone()),
        year: details.and_then(|details| details.year),
        poster_url: opening.poster.clone(),
        runtime_minutes: None,
        total_episodes: None,
        genres: None,
        page_count: details.and_then(|details| details.page_count),
        authors: Some(authors.collect()),
        url: None,
        status: Some(Status::WantToWatch),
        rating: None,
        notes: None,
        current_season: None,
        current_episode: None,
        episodes_watched: None,
        pages_read: None,
        edition_pages: None,
        edition_id: None,
        isbn: opening.isbn.clone(),
        language: Some(lang.server_code().to_owned()),
        is_favorite: None,
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::{Kind, Status};
    use renar_model_i18n::Lang;
    use renar_ui_shared::Opening;
    use serde_json::json;

    use super::{Facts, new_entry};
    use crate::testing::entry;

    fn opening() -> Opening {
        Opening {
            kind: Kind::Book,
            title_id: Some(2),
            name: "Meridian".into(),
            poster: Some("/card".into()),
            entry: None,
            isbn: Some("9780306406157".into()),
        }
    }

    #[test]
    fn the_library_comes_before_the_screen_that_opened_the_page() {
        let own = entry(&json!({
            "year": 2002, "poster_url": "/book", "page_count": 0,
            "authors": [{"id": 1, "name": "A. Writer"}, {"id": 2, "name": "B. Writer"}],
            "edition": {"edition_id": 5, "poster_url": "/edition"}
        }));
        let facts = Facts::new(&opening(), Some(&own), None);
        assert_eq!(facts.title, "Winter Meridian");
        assert_eq!(facts.cover.as_deref(), Some("/edition"));
        assert_eq!(facts.authors, "A. Writer, B. Writer");
        assert_eq!((facts.year, facts.pages), (Some(2002), None));
    }

    #[test]
    fn an_edition_without_a_cover_has_the_books() {
        let own = entry(&json!({"poster_url": "/book", "edition": {"edition_id": 5}}));
        let facts = Facts::new(&opening(), Some(&own), None);
        assert_eq!(facts.cover.as_deref(), Some("/book"));
    }

    #[test]
    fn a_book_from_elsewhere_shows_its_card_until_the_catalog_answers() {
        let facts = Facts::new(&opening(), None, None);
        assert_eq!(
            (&*facts.title, facts.cover.as_deref()),
            ("Meridian", Some("/card"))
        );
        assert_eq!((facts.year, facts.pages, &*facts.authors), (None, None, ""));
    }

    #[test]
    fn a_new_book_is_one_to_read_in_the_edition_found() {
        let new = new_entry(&opening(), None, Lang::Galician);
        assert_eq!(new.status, Some(Status::WantToWatch));
        assert_eq!(new.isbn.as_deref(), Some("9780306406157"));
        assert_eq!(new.edition_id, None, "the server refuses both at once");
        assert_eq!(new.language.as_deref(), Some("gl"));
        let new = new_entry(&opening(), None, Lang::Brazilian);
        assert_eq!(new.language.as_deref(), Some("pt"), "all the server knows");
    }
}
