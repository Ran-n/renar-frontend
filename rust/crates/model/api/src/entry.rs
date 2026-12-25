/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:11.160607
+ Revised: 	2026/12/25 01:41:25.653396
*/

//! One title in the reader's library.

use crate::{CatalogKind, Entry, Kind, Status};

impl From<CatalogKind> for Kind {
    fn from(kind: CatalogKind) -> Self {
        match kind {
            CatalogKind::Film => Self::Film,
            CatalogKind::Series => Self::TvShow,
            CatalogKind::Book => Self::Book,
        }
    }
}

impl From<Kind> for CatalogKind {
    fn from(kind: Kind) -> Self {
        match kind {
            Kind::Film => Self::Film,
            Kind::TvShow => Self::Series,
            Kind::Book => Self::Book,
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
        }
    }
}

impl Entry {
    /// The bar under the poster, 0 to 1: a series under way. None draws no bar.
    #[must_use]
    pub fn progress(&self) -> Option<f64> {
        let total = self.total_episodes.filter(|&n| n > 0)?;
        let under_way = !matches!(self.status, Status::WantToWatch | Status::Completed);
        (self.media_type == Kind::TvShow && under_way)
            .then(|| (f64::from(self.episodes_watched) / f64::from(total)).min(1.0))
    }

    /// Where a series is, as season and episode; None for a film, a book or a series not begun.
    #[must_use]
    pub fn position(&self) -> Option<String> {
        let (season, episode) = (self.current_season?, self.current_episode?);
        (self.media_type == Kind::TvShow).then(|| format!("{season}\u{d7}{episode:02}"))
    }
}

#[cfg(test)]
mod tests {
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
    fn a_series_under_way_has_a_bar() {
        assert_eq!(show("watching", 9).progress(), Some(0.5));
    }

    #[test]
    fn more_watched_than_known_stays_full() {
        assert_eq!(show("paused", 40).progress(), Some(1.0));
    }

    #[test]
    fn planned_and_finished_have_none() {
        assert_eq!(show("want_to_watch", 0).progress(), None);
        assert_eq!(show("completed", 18).progress(), None);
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
    fn a_kind_is_the_same_in_both_vocabularies() {
        for kind in Kind::ALL {
            assert_eq!(Kind::from(CatalogKind::from(kind)), kind);
        }
    }
}
