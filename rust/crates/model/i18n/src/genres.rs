/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 05:02:08.926315
+ Revised: 	2026/12/27 05:02:08.926315
*/

//! The genres of films and series in each language. The server sends them as TMDB names them in English, and a book's
//! as Open Library's readers wrote them.

use crate::Lang;

/// TMDB's genres of films and of series (`/genre/movie/list` and `/genre/tv/list`). Only these are translated: any
/// other word may be one of the app's own texts with another meaning.
pub const GENRES: [&str; 27] = [
    "Action",
    "Action & Adventure",
    "Adventure",
    "Animation",
    "Comedy",
    "Crime",
    "Documentary",
    "Drama",
    "Family",
    "Fantasy",
    "History",
    "Horror",
    "Kids",
    "Music",
    "Mystery",
    "News",
    "Reality",
    "Romance",
    "Sci-Fi & Fantasy",
    "Science Fiction",
    "Soap",
    "TV Movie",
    "Talk",
    "Thriller",
    "War",
    "War & Politics",
    "Western",
];

impl Lang {
    /// The genre `name` in this language, whatever its capitals ("Science fiction" of a book). One that isn't TMDB's
    /// stays as it came, and so does every one in English.
    #[must_use]
    pub fn genre(self, name: &str) -> &str {
        if self == Self::English {
            return name;
        }
        GENRES
            .into_iter()
            .find(|genre| genre.eq_ignore_ascii_case(name))
            .map_or(name, |genre| self.tr(genre))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_genre_has_words_in_every_language() {
        for lang in Lang::ALL {
            for genre in GENRES {
                assert!(lang.find(genre).is_some(), "{lang:?}: {genre}");
            }
        }
    }

    #[test]
    fn a_genre_reads_in_the_language() {
        assert_eq!(Lang::Galician.genre("Science Fiction"), "Ciencia ficción");
        assert_eq!(
            Lang::Brazilian.genre("science fiction"),
            "Ficção científica"
        );
        assert_eq!(Lang::English.genre("science fiction"), "science fiction");
    }

    #[test]
    fn a_subject_that_is_another_text_of_the_app_stays_as_it_came() {
        assert_ne!(Lang::Galician.tr("Library"), "Library");
        assert_eq!(Lang::Galician.genre("Library"), "Library");
        assert_eq!(Lang::Galician.genre("Dystopias"), "Dystopias");
    }
}
