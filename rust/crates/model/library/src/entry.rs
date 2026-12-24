/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:11.160607
+ Revised: 	2026/12/24 09:41:11.160607
*/

//! One title in the reader's library.

use serde::Deserialize;

/// What a title is.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Kind {
    /// A film.
    Film,
    /// A series.
    TvShow,
    /// A book.
    Book,
}

impl Kind {
    /// The server's word for it, as queries take it.
    #[must_use]
    pub const fn wire(self) -> &'static str {
        match self {
            Self::Film => "film",
            Self::TvShow => "tv_show",
            Self::Book => "book",
        }
    }
}

/// Where the reader is with a title.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Status {
    /// Not started.
    WantToWatch,
    /// Under way.
    Watching,
    /// Set aside.
    Paused,
    /// Finished.
    Completed,
    /// Given up.
    Dropped,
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

    /// The server's word for it, as queries take it.
    #[must_use]
    pub const fn wire(self) -> &'static str {
        match self {
            Self::WantToWatch => "want_to_watch",
            Self::Watching => "watching",
            Self::Paused => "paused",
            Self::Completed => "completed",
            Self::Dropped => "dropped",
        }
    }

    /// The English label.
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

/// One title in the library, as `GET /media` lists it.
#[derive(Debug, Clone, PartialEq, Deserialize)]
pub struct Entry {
    /// The entry's id.
    pub id: i64,
    /// What it is.
    pub media_type: Kind,
    /// The shared title's id, absent for a title the catalog doesn't know.
    pub title_id: Option<i64>,
    /// The title in the reader's language.
    pub display_title: String,
    /// Year of release.
    pub year: Option<i32>,
    /// The poster's path on the server.
    pub poster_url: Option<String>,
    /// The backdrop's path on the server.
    pub backdrop_url: Option<String>,
    /// Where the reader is with it.
    pub status: Status,
    /// The reader's rating, 1 to 100.
    pub rating: Option<u8>,
    /// Whether it is a favourite.
    #[serde(default)]
    pub is_favorite: bool,
    /// Episodes of the whole series.
    pub total_episodes: Option<u32>,
    /// Episodes the reader has watched.
    #[serde(default)]
    pub episodes_watched: u32,
    /// The season the reader is on.
    pub current_season: Option<u32>,
    /// The episode the reader is on.
    pub current_episode: Option<u32>,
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

    /// The small line over the title: where a series is, else the status.
    #[must_use]
    pub fn position(&self) -> String {
        match (self.media_type, self.current_season, self.current_episode) {
            (Kind::TvShow, Some(season), Some(episode)) => format!("{season}\u{d7}{episode:02}"),
            _ => self.status.label().to_owned(),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn show(status: &str, watched: u32) -> Entry {
        let json = format!(
            r#"{{"id":1,"media_type":"tv_show","title_id":2,"display_title":"A","year":2001,"poster_url":null,
            "backdrop_url":null,"status":"{status}","rating":null,"is_favorite":false,"total_episodes":18,
            "episodes_watched":{watched},"current_season":1,"current_episode":9,"extra":"ignored"}}"#
        );
        serde_json::from_str(&json).expect("a library entry")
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
    fn the_small_line_names_the_episode_or_the_status() {
        assert_eq!(show("watching", 9).position(), "1\u{d7}09");
        let film = Entry {
            media_type: Kind::Film,
            ..show("completed", 0)
        };
        assert_eq!(film.position(), "Finished");
    }
}
