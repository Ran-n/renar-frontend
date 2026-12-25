/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 00:06:40.120155
+ Revised: 	2026/12/25 14:19:33.769218
*/

//! What the reader watched, when, where, and how much they liked it.

use jiff::ZonedDateTime;
use renar_model_api::{
    EpisodeBulk, EpisodeSet, RatingsSummary, RewatchCreate, SeasonRating, StreamingProvider,
    UndoRewatch, WatchDateEdit, WatchEvent, WatchEventDateEdit, WatchPlaceEdit, WatchPlaceSet,
    WatchScreen, Watched,
};
use reqwest::Method;
use serde_json::json;

use crate::{Api, ApiError};

/// An episode, by its number in the season of what `of` is the id of: a library entry, or a title where a call says so.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub struct EpisodeRef {
    /// The entry's id, or the title's.
    pub of: i64,
    /// The season's number.
    pub season: i32,
    /// The episode's number.
    pub episode: i32,
}

impl EpisodeRef {
    /// Its place under `/media`.
    pub(crate) fn path(self) -> String {
        format!(
            "/media/{}/episodes/{}/{}",
            self.of, self.season, self.episode
        )
    }
}

/// How much of an entry is meant.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum Part {
    /// All of it: a film, a book, a whole series.
    Whole,
    /// One season.
    Season(i32),
    /// One episode of a season.
    Episode(i32, i32),
}

impl Part {
    const fn season(self) -> Option<i32> {
        match self {
            Self::Whole => None,
            Self::Season(season) | Self::Episode(season, _) => Some(season),
        }
    }

    const fn episode(self) -> Option<i32> {
        match self {
            Self::Episode(_, episode) => Some(episode),
            Self::Whole | Self::Season(_) => None,
        }
    }
}

/// One watch of an entry.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum Watch {
    /// The first watch of an episode, or a film's newest one.
    Of(Part),
    /// A watch by its own id.
    Event(i64),
}

/// A moment and the clock it was read on.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct When(pub ZonedDateTime);

impl When {
    fn minutes_east(&self) -> i32 {
        self.0.offset().seconds() / 60
    }
}

/// Where a watch happened; what isn't said is `None`.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct WatchPlace {
    /// What it was seen on.
    pub screen: Option<WatchScreen>,
    /// The platform it came from, by its id.
    pub provider: Option<i64>,
}

/// The platforms a watch can name.
#[derive(Debug, Clone, PartialEq)]
pub struct Platforms {
    /// Those offered in the reader's countries first.
    pub services: Vec<StreamingProvider>,
    /// False when the catalog was down and the server listed what it had kept: not worth keeping.
    pub complete: bool,
}

impl Api {
    /// The episodes of an entry the reader has watched, and what they gave them.
    pub async fn watched(&self, entry: i64) -> Result<Watched, ApiError> {
        self.get(&format!("/media/{entry}/episodes")).answer().await
    }

    /// Writes whether an episode is watched, and its rating.
    pub async fn set_episode(
        &self,
        of: EpisodeRef,
        write: &EpisodeSet,
    ) -> Result<RatingsSummary, ApiError> {
        let call = self.call(Method::PUT, &of.path()).json(write);
        call.moves_home().answer().await
    }

    /// Writes whether several episodes of a season are watched.
    pub async fn set_episodes(
        &self,
        entry: i64,
        write: &EpisodeBulk,
    ) -> Result<RatingsSummary, ApiError> {
        let call = self.call(Method::POST, &format!("/media/{entry}/episodes/bulk"));
        call.json(write).moves_home().answer().await
    }

    /// Rates a season the reader has watched whole, 1 to 100.
    pub async fn rate_season(
        &self,
        entry: i64,
        season: i32,
        rating: i32,
    ) -> Result<SeasonRating, ApiError> {
        let path = format!("/media/{entry}/seasons/{season}/rating");
        let call = self.call(Method::PUT, &path);
        let call = call.json(&json!({ "rating": rating }));
        call.moves_home().answer().await
    }

    /// Takes a season's rating off.
    pub async fn unrate_season(&self, entry: i64, season: i32) -> Result<(), ApiError> {
        let path = format!("/media/{entry}/seasons/{season}/rating");
        let call = self.call(Method::DELETE, &path);
        call.moves_home().done().await
    }

    /// Counts one more watch of `part`.
    pub async fn rewatch(&self, entry: i64, part: Part) -> Result<RatingsSummary, ApiError> {
        let call = self.rewatches(Method::POST, entry, part);
        call.answer().await
    }

    /// Takes the last extra watch of `part` back.
    pub async fn undo_rewatch(&self, entry: i64, part: Part) -> Result<UndoRewatch, ApiError> {
        let call = self.rewatches(Method::DELETE, entry, part);
        call.answer().await
    }

    fn rewatches(&self, method: Method, entry: i64, part: Part) -> crate::call::Call<'_> {
        let body = RewatchCreate {
            season: part.season(),
            episode: part.episode(),
            ..RewatchCreate::default()
        };
        let call = self.call(method, &format!("/media/{entry}/rewatch"));
        call.json(&body).moves_home()
    }

    /// Every watch of `part`.
    pub async fn watch_events(&self, entry: i64, part: Part) -> Result<Vec<WatchEvent>, ApiError> {
        let call = self.get(&format!("/media/{entry}/rewatch-events"));
        let call = call.maybe("season", part.season());
        call.maybe("episode", part.episode()).answer().await
    }

    /// Takes one watch away.
    pub async fn remove_watch(&self, entry: i64, event: i64) -> Result<RatingsSummary, ApiError> {
        let call = self.call(Method::DELETE, &event_path(entry, event));
        call.moves_home().answer().await
    }

    /// Rates one watch, or takes its rating off.
    pub async fn rate_watch(
        &self,
        entry: i64,
        event: i64,
        rating: Option<i32>,
    ) -> Result<RatingsSummary, ApiError> {
        let call = self.call(Method::PATCH, &event_path(entry, event));
        let call = call.json(&json!({ "rating": rating }));
        call.moves_home().answer().await
    }

    /// Says when a watch happened.
    pub async fn set_watch_date(
        &self,
        entry: i64,
        watch: Watch,
        when: &When,
    ) -> Result<RatingsSummary, ApiError> {
        let (watched_at, minutes) = (when.0.timestamp(), Some(when.minutes_east()));
        let call = match watch {
            Watch::Of(part) => {
                let body = WatchDateEdit {
                    season: part.season(),
                    episode: part.episode(),
                    watched_at,
                    utc_offset_minutes: minutes,
                };
                let path = format!("/media/{entry}/watch-date");
                self.call(Method::PATCH, &path).json(&body)
            }
            Watch::Event(event) => {
                let body = WatchEventDateEdit {
                    watched_at,
                    utc_offset_minutes: minutes,
                };
                let path = format!("{}/date", event_path(entry, event));
                self.call(Method::PATCH, &path).json(&body)
            }
        };
        call.moves_home().answer().await
    }

    /// Says where a watch happened; an empty place clears it.
    pub async fn set_watch_place(
        &self,
        entry: i64,
        watch: Watch,
        place: WatchPlace,
    ) -> Result<RatingsSummary, ApiError> {
        let WatchPlace { screen, provider } = place;
        let call = match watch {
            Watch::Of(part) => {
                let body = WatchPlaceEdit {
                    screen,
                    provider_id: provider,
                    season: part.season(),
                    episode: part.episode(),
                };
                let path = format!("/media/{entry}/watch-place");
                self.call(Method::PUT, &path).json(&body)
            }
            Watch::Event(event) => {
                let body = WatchPlaceSet {
                    screen,
                    provider_id: provider,
                };
                let path = format!("{}/place", event_path(entry, event));
                self.call(Method::PUT, &path).json(&body)
            }
        };
        call.moves_home().answer().await
    }

    /// The platforms a watch can name, those of `countries` first.
    pub async fn platforms(&self, countries: &[String]) -> Result<Platforms, ApiError> {
        let call = self.get("/streaming/providers");
        let call = countries
            .iter()
            .fold(call, |call, country| call.with("country", country));
        let answer = call.shared().await?;
        Ok(Platforms {
            services: answer.read()?,
            complete: answer.header("x-catalog-partial") != Some("1"),
        })
    }
}

fn event_path(entry: i64, event: i64) -> String {
    format!("/media/{entry}/rewatch-events/{event}")
}
