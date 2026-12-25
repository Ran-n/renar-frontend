/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.445860
+ Revised: 	2026/12/26 00:30:49.596843
*/

//! Adding a title of the catalog to the library.

use renar_model_api::{AuthorIn, Details, Entry, Found, Kind, NewEntry, Status};
use renar_model_i18n::Lang;
use renar_platform_api::{Api, ApiError};

/// Adds `found` as planned. The server completes a book by itself; a film's or series' details go with it.
pub async fn add(api: &Api, found: &Found, lang: Lang) -> Result<Entry, ApiError> {
    let kind = Kind::from(found.kind);
    let new = if kind == Kind::Book {
        book(found, lang)
    } else {
        screen(found, api.details(found.id, lang).await?)
    };
    api.add_entry(&new).await
}

fn screen(found: &Found, details: Details) -> NewEntry {
    NewEntry {
        runtime_minutes: details.runtime_minutes,
        total_episodes: details.total_episodes,
        genres: Some(details.genres),
        ..planned(found)
    }
}

fn book(found: &Found, lang: Lang) -> NewEntry {
    let authors = found.authors.iter().map(|author| AuthorIn {
        name: author.name.clone(),
    });
    NewEntry {
        page_count: found.page_count,
        authors: Some(authors.collect()),
        language: Some(lang.server_code().to_owned()),
        ..planned(found)
    }
}

/// What every kind is added with.
fn planned(found: &Found) -> NewEntry {
    NewEntry {
        media_type: Kind::from(found.kind),
        title_id: Some(found.id),
        title: Some(found.title.clone()),
        year: found.year,
        poster_url: found.poster_url.clone(),
        status: Some(Status::WantToWatch),
        runtime_minutes: None,
        total_episodes: None,
        genres: None,
        page_count: None,
        authors: None,
        url: None,
        rating: None,
        notes: None,
        current_season: None,
        current_episode: None,
        episodes_watched: None,
        pages_read: None,
        edition_pages: None,
        edition_id: None,
        isbn: None,
        language: None,
        is_favorite: None,
    }
}

#[cfg(test)]
mod tests {
    use renar_model_i18n::Lang;
    use serde_json::{from_value, json, to_value};

    use super::{book, screen};

    #[test]
    fn a_book_goes_with_its_authors_and_the_reader_s_language() {
        let found = json!({
            "id": 7, "type": "book", "title": "Winter Meridian", "year": 2001, "page_count": 310,
            "authors": [{"name": "A. Reader"}]
        });
        let found = from_value(found).expect("a catalog title");
        let brazilian = book(&found, Lang::Brazilian);
        assert_eq!(
            brazilian.language.as_deref(),
            Some("pt"),
            "all the server knows"
        );
        let new = book(&found, Lang::Galician);
        let sent = json!({
            "media_type": "book", "title_id": 7, "title": "Winter Meridian", "year": 2001, "page_count": 310,
            "authors": [{"name": "A. Reader"}], "language": "gl", "status": "want_to_watch"
        });
        assert_eq!(to_value(new).expect("a body"), sent);
    }

    #[test]
    fn a_series_goes_with_its_length_and_genres() {
        let title = json!({
            "id": 8, "type": "series", "title": "Low Tide", "runtime_minutes": 50, "total_episodes": 12,
            "genres": ["Drama"]
        });
        let found = from_value(title.clone()).expect("a catalog title");
        let new = screen(&found, from_value(title).expect("its details"));
        let sent = json!({
            "media_type": "tv_show", "title_id": 8, "title": "Low Tide", "runtime_minutes": 50,
            "total_episodes": 12, "genres": ["Drama"], "status": "want_to_watch"
        });
        assert_eq!(to_value(new).expect("a body"), sent);
    }
}
