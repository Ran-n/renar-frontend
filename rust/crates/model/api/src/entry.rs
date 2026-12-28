/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:11.160607
+ Revised: 	2026/12/28 05:36:11.395403
*/

//! One title in the reader's library.

use crate::{CatalogKind, Entry, Kind, Status};

impl From<CatalogKind> for Kind {
    fn from(kind: CatalogKind) -> Self {
        match kind {
            CatalogKind::Film => Self::Film,
            CatalogKind::Series => Self::TvShow,
            CatalogKind::Book => Self::Book,
            CatalogKind::Unknown => Self::Unknown,
        }
    }
}

impl From<Kind> for CatalogKind {
    fn from(kind: Kind) -> Self {
        match kind {
            Kind::Film => Self::Film,
            Kind::TvShow => Self::Series,
            Kind::Book => Self::Book,
            Kind::Unknown => Self::Unknown,
        }
    }
}

impl Status {
    /// Every status, in the order the filter shows them.
    pub const FILTERS: [Self; 5] = [
        Self::Watching,
        Self::WantToWatch,
        Self::Paused,
        Self::Completed,
        Self::Dropped,
    ];

    /// Its name in English, a text to translate.
    #[must_use]
    pub const fn label(self) -> &'static str {
        match self {
            Self::WantToWatch => "Planned",
            Self::Watching => "In progress",
            Self::Paused => "Paused",
            Self::Completed => "Finished",
            Self::Dropped => "Dropped",
            Self::Unknown => "Other",
        }
    }

    /// Its name in English for a title of `kind`, a text to translate: a book is read, not watched.
    #[must_use]
    pub const fn label_of(self, kind: Kind) -> &'static str {
        match (kind, self) {
            (Kind::Book, Self::WantToWatch) => "Want to read",
            (Kind::Book, Self::Watching) => "Reading",
            (Kind::Book, Self::Completed) => "Read",
            _ => self.label(),
        }
    }
}

impl Entry {
    /// Where a series is, as season and episode; None for a film, a book or a series not begun.
    #[must_use]
    pub fn position(&self) -> Option<String> {
        let (season, episode) = (self.current_season?, self.current_episode?);
        (self.media_type == Kind::TvShow).then(|| format!("{season}\u{d7}{episode:02}"))
    }
}

#[cfg(test)]
mod tests {
    use crate::{DiaryEntry, DiaryKind, EditionSource, WatchScreen};

    use super::*;

    fn show(status: &str, watched: i32) -> Entry {
        serde_json::from_value(serde_json::json!({
            "id": 1, "media_type": "tv_show", "title_id": 2, "title": "A", "display_title": "A", "year": 2001,
            "status": status, "is_favorite": false, "total_episodes": 18, "episodes_watched": watched,
            "current_season": 1, "current_episode": 9, "created_at": "2026-12-24T20:15:30.123456Z",
            "updated_at": "2026-12-24T21:15:30+01:00", "extra": "ignored"
        }))
        .expect("a library entry")
    }

    #[test]
    fn what_a_newer_server_calls_something_leaves_the_rest_of_a_list_readable() {
        let entry = |kind: &str, status: &str, source: &str| {
            serde_json::json!({
                "id": 1, "media_type": kind, "title": "A", "display_title": "A", "status": status,
                "is_favorite": false, "episodes_watched": 0, "edition_source": source,
                "created_at": "2026-12-24T20:15:30Z", "updated_at": "2026-12-24T20:15:30Z"
            })
        };
        let list = serde_json::json!([
            entry("concert", "attended", "cover"),
            entry("book", "watching", "isbn")
        ]);
        let list: Vec<Entry> = serde_json::from_value(list).expect("a library");
        let words = |entry: &Entry| (entry.media_type, entry.status, entry.edition_source);
        assert_eq!(words(&list[0]), (Kind::Unknown, Status::Unknown, None));
        let isbn = Some(EditionSource::Isbn);
        assert_eq!(words(&list[1]), (Kind::Book, Status::Watching, isbn));
        assert_eq!(list[0].status.label_of(list[0].media_type), "Other");
    }

    #[test]
    fn a_watch_somewhere_new_is_one_with_no_place() {
        let watch = |screen: &str| {
            let watch = serde_json::json!({
                "type": "visit", "item_id": 1, "title_id": 2, "media_type": "museum", "title": "A",
                "watched_at": "2026-12-24T20:15:30Z", "date_origin": "guessed", "screen": screen
            });
            serde_json::from_value::<DiaryEntry>(watch).expect("a watch")
        };
        let new = watch("glasses");
        let known = (new.kind, new.date_origin, new.screen);
        assert_eq!(known, (DiaryKind::Unknown, None, None));
        assert_eq!(watch("tv").screen, Some(WatchScreen::Tv));
    }

    #[test]
    fn only_a_series_has_a_position() {
        assert_eq!(show("watching", 9).position().as_deref(), Some("1\u{d7}09"));
        let film = Entry {
            media_type: Kind::Film,
            ..show("completed", 0)
        };
        assert_eq!(film.position(), None);
    }

    #[test]
    fn a_book_is_read_and_not_watched() {
        assert_eq!(Status::Completed.label_of(Kind::Book), "Read");
        assert_eq!(Status::Paused.label_of(Kind::Book), "Paused");
        assert_eq!(Status::Completed.label_of(Kind::Film), "Finished");
    }

    #[test]
    fn a_kind_is_the_same_in_both_vocabularies() {
        for kind in Kind::ALL {
            assert_eq!(Kind::from(CatalogKind::from(kind)), kind);
        }
    }
}
