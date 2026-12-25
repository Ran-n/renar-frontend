/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.608553
+ Revised: 	2026/12/25 02:50:28.608553
*/

//! Asking the catalog. It has no list of every kind at once, so "All" is three questions asked together.

use std::collections::{BTreeMap, HashSet};

use futures_util::future::join3;
use renar_model_api::{Found, Kind, Ratings};
use renar_platform_api::{Api, ApiError};

use crate::ask::{Ask, Feed};

/// Titles whose grades the server gives at once.
const GRADES_AT_ONCE: usize = 100;

/// What came.
#[derive(Debug)]
pub struct Answer {
    /// The titles.
    pub rows: Vec<Found>,
    /// Why there are no books among them, when "All" could only bring films and series.
    pub no_books: Option<ApiError>,
}

/// The titles `ask` is about.
pub async fn fetch(api: &Api, ask: &Ask) -> Result<Answer, ApiError> {
    if let Some(kind) = ask.filters.kind {
        let rows = once(one_kind(api, ask, kind).await?);
        return Ok(Answer {
            rows,
            no_books: None,
        });
    }
    let (films, series, books) = join3(
        one_kind(api, ask, Kind::Film),
        one_kind(api, ask, Kind::TvShow),
        one_kind(api, ask, Kind::Book),
    )
    .await;
    all(films, series, books)
}

async fn one_kind(api: &Api, ask: &Ask, kind: Kind) -> Result<Vec<Found>, ApiError> {
    match ask.filters.feed {
        _ if !ask.search.is_empty() => api.search(&ask.search, kind, ask.lang).await,
        Feed::Trending => api.trending(kind, ask.lang).await,
        Feed::Popular => api.popular(kind, ask.lang).await,
    }
}

type Titles = Result<Vec<Found>, ApiError>;

/// Films, then series, then books. Without the books the rest is still worth showing.
fn all(films: Titles, series: Titles, books: Titles) -> Result<Answer, ApiError> {
    let mut rows = films?;
    rows.extend(series?);
    let no_books = match books {
        Ok(books) => {
            rows.extend(books);
            None
        }
        Err(error) => Some(error),
    };
    Ok(Answer {
        rows: once(rows),
        no_books,
    })
}

/// Each title once: two cards of the same one couldn't be told apart.
fn once(rows: Vec<Found>) -> Vec<Found> {
    let mut known = HashSet::new();
    rows.into_iter()
        .filter(|row| known.insert(row.id))
        .collect()
}

/// What Renar's readers give each of `titles`, one that nobody graded too.
pub async fn grades(api: &Api, titles: &[i64]) -> Result<BTreeMap<i64, Ratings>, ApiError> {
    let mut grades = BTreeMap::new();
    for some in titles.chunks(GRADES_AT_ONCE) {
        let given = api.ratings_of(some).await?;
        grades.extend(some.iter().map(|&id| {
            let grade = given.get(&id.to_string()).cloned();
            (id, grade.unwrap_or_default())
        }));
    }
    Ok(grades)
}

#[cfg(test)]
mod tests {
    use renar_model_api::Found;
    use renar_platform_api::ApiError;

    use super::all;

    fn titles(kind: &str, ids: &[i64]) -> Vec<Found> {
        let title = |id: &i64| {
            serde_json::from_value(
                serde_json::json!({"id": id, "type": kind, "title": "Winter Meridian"}),
            )
            .expect("a catalog title")
        };
        ids.iter().map(title).collect()
    }

    fn ids(rows: &[Found]) -> Vec<i64> {
        rows.iter().map(|row| row.id).collect()
    }

    #[test]
    fn all_is_films_then_series_then_books_each_once() {
        let answer = all(
            Ok(titles("film", &[3, 1, 3])),
            Ok(titles("series", &[2])),
            Ok(titles("book", &[5])),
        )
        .expect("an answer");
        assert_eq!(ids(&answer.rows), [3, 1, 2, 5]);
        assert_eq!(answer.no_books, None);
    }

    #[test]
    fn without_the_books_films_and_series_are_still_shown() {
        let answer = all(
            Ok(titles("film", &[1])),
            Ok(titles("series", &[2])),
            Err(ApiError::Unreachable),
        )
        .expect("an answer");
        assert_eq!(ids(&answer.rows), [1, 2]);
        assert_eq!(answer.no_books, Some(ApiError::Unreachable));
    }

    #[test]
    fn without_the_films_there_is_no_answer() {
        let answer = all(Err(ApiError::Unreachable), Ok(Vec::new()), Ok(Vec::new()));
        assert_eq!(answer.err(), Some(ApiError::Unreachable));
    }
}
