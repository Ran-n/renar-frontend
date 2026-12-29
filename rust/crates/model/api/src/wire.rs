//! What the app and the server send each other. Written by `scripts/wire.py` from the backend's schema.
//! In a request a missing field is left to the server; in `EntryChange` and `PremiumStyle` `Some(None)` clears one.

#![expect(missing_docs, reason = "the names are the server's own")]
#![expect(
    clippy::struct_excessive_bools,
    reason = "the shapes are the server's own"
)]
#![expect(
    clippy::option_option,
    reason = "null, a value and not sent are three things"
)]

use std::collections::BTreeMap;

use jiff::Timestamp;
use jiff::civil::Date;
use serde::de::value::Error as Unread;
use serde::de::{DeserializeOwned, IntoDeserializer};
use serde::{Deserialize, Deserializer, Serialize};

/// Tells a field sent as null, `Some(None)`, from one that wasn't sent.
fn sent<'de, D: Deserializer<'de>, T: Deserialize<'de>>(
    field: D,
) -> Result<Option<Option<T>>, D::Error> {
    Option::deserialize(field).map(Some)
}

/// The word of a field that may be empty; one that a newer server has and this app doesn't is none.
fn known<'de, D: Deserializer<'de>, T: DeserializeOwned>(field: D) -> Result<Option<T>, D::Error> {
    let word: Option<String> = Option::deserialize(field)?;
    Ok(word
        .and_then(|word| T::deserialize(IntoDeserializer::<Unread>::into_deserializer(word)).ok()))
}

/// The server's `CatalogAdaptationOut`.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Adaptation {
    pub id: i64,
    #[serde(rename = "type")]
    pub kind: CatalogKind,
    pub title: String,
    pub year: Option<i32>,
    pub poster_url: Option<String>,
    #[serde(rename = "match")]
    pub fit: AdaptationMatch,
    pub in_library: bool,
}

/// The server's `AdaptationMatch`.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum AdaptationMatch {
    #[serde(rename = "direct")]
    Direct,
    #[serde(rename = "part")]
    Part,
    #[serde(rename = "whole")]
    Whole,
    /// One a newer server has.
    #[serde(other)]
    Unknown,
}

impl AdaptationMatch {
    /// All of them this app knows, in the server's order.
    pub const ALL: [Self; 3] = [Self::Direct, Self::Part, Self::Whole];

    /// The server's word for it.
    #[must_use]
    pub const fn wire(self) -> &'static str {
        match self {
            Self::Direct => "direct",
            Self::Part => "part",
            Self::Whole => "whole",
            Self::Unknown => "unknown",
        }
    }
}

/// The server's `AppReleaseOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct AppRelease {
    pub id: i64,
    pub platform: String,
    pub version: String,
    pub size_bytes: i64,
    pub sha256: String,
    pub blake3: String,
    pub notes: Option<String>,
    pub signature: Option<String>,
    pub uploaded_at: Timestamp,
    pub download_url: String,
}

/// The server's `ArtworkOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct Artwork {
    pub artwork_id: String,
    pub preview_url: String,
    pub url: String,
}

/// The server's `AuthenticatorCode`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct AuthenticatorCode {
    pub code: String,
}

/// The server's `AuthenticatorConfirmed`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct AuthenticatorConfirmed {
    pub recovery_codes: Vec<String>,
    pub access_token: Option<String>,
    pub token_type: Option<String>,
}

/// The server's `AuthenticatorSecret`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct AuthenticatorSecret {
    pub secret: String,
    pub otpauth_uri: String,
}

/// The server's `AuthenticatorStatus`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct AuthenticatorStatus {
    pub enabled: bool,
    pub required: bool,
    pub recovery_codes_left: i32,
}

/// The server's `AuthorOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct Author {
    pub id: i64,
    pub name: String,
}

/// The server's `AuthorIn`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct AuthorIn {
    pub name: String,
}

/// The server's `BadgeOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct Badge {
    pub id: i64,
    pub code: String,
    pub tier: i32,
    pub count: i32,
    pub earned_at: Timestamp,
    pub title: Option<BadgeTitle>,
    pub rank: Option<i32>,
    pub days: Option<i32>,
    pub top_tier: Option<i32>,
    #[serde(default)]
    pub is_complete: bool,
    #[serde(default)]
    pub most_watched: Vec<i32>,
}

/// The server's `BadgeKindOut`.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct BadgeKind {
    pub code: String,
    pub subject: Subject,
    pub thresholds: Vec<i32>,
    #[serde(default)]
    pub days: Vec<i32>,
}

/// The server's `BadgeProgressOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct BadgeProgress {
    pub code: String,
    pub count: i32,
    pub next_threshold: Option<i32>,
    pub next_days: Option<i32>,
    pub title: Option<BadgeTitle>,
}

/// The server's `BadgeShelfOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct BadgeShelf {
    pub badges: Vec<Badge>,
    pub streak: Streak,
}

/// The server's `BadgeShowcaseSet`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct BadgeShowcaseSet {
    pub badge_ids: Vec<i64>,
}

/// The server's `BadgeTitleOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct BadgeTitle {
    pub id: i64,
    pub title: String,
}

/// The server's `BadgesSeenOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct BadgesMarked {
    pub marked: i32,
    pub ignored: i32,
}

/// The server's `BadgesSeen`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct BadgesSeen {
    pub ids: Vec<i64>,
}

/// The server's `BookAuthorOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct BookAuthor {
    pub name: String,
}

/// The server's `CatalogCastOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct Cast {
    pub id: i64,
    pub name: String,
    pub profile_url: Option<String>,
    #[serde(default)]
    pub character: String,
}

/// The server's `CatalogType`.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum CatalogKind {
    #[serde(rename = "film")]
    Film,
    #[serde(rename = "series")]
    Series,
    #[serde(rename = "book")]
    Book,
    /// One a newer server has.
    #[serde(other)]
    Unknown,
}

impl CatalogKind {
    /// All of them this app knows, in the server's order.
    pub const ALL: [Self; 3] = [Self::Film, Self::Series, Self::Book];

    /// The server's word for it.
    #[must_use]
    pub const fn wire(self) -> &'static str {
        match self {
            Self::Film => "film",
            Self::Series => "series",
            Self::Book => "book",
            Self::Unknown => "unknown",
        }
    }
}

/// The server's `ChangeUnconfirmedEmailRequest`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct ChangeUnconfirmedEmailRequest {
    pub username: String,
    pub password: String,
    pub email: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub code: Option<String>,
}

/// The server's `ChangeUnconfirmedEmailResult`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct ChangeUnconfirmedEmailResult {
    pub email: String,
}

/// The server's `ChangeUnconfirmedEmailSessionRequest`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct ChangeUnconfirmedEmailSessionRequest {
    pub email: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub current_password: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub code: Option<String>,
}

/// The server's `CommentOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct Comment {
    pub id: i64,
    pub user_id: Option<i64>,
    pub parent_id: Option<i64>,
    pub username: Option<String>,
    pub avatar: Option<String>,
    pub badge: Option<String>,
    pub ring_color: Option<String>,
    pub name_color: Option<String>,
    pub background: Option<String>,
    #[serde(default)]
    pub is_reviewer: bool,
    #[serde(default)]
    pub is_tester: bool,
    pub text: String,
    pub created_at: Timestamp,
    pub likes: i32,
    pub dislikes: i32,
    pub liked_by_me: bool,
    pub disliked_by_me: bool,
    pub mine: bool,
    pub reported_by_me: bool,
    pub seen_by_author: bool,
    pub author_rating: Option<i32>,
    #[serde(default)]
    pub replies: Vec<Comment>,
}

/// The server's `CommentCreate`.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct CommentCreate {
    pub media_type: Kind,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub title_id: Option<i64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub title: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub season: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub episode: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub parent_id: Option<i64>,
    pub text: String,
}

/// The server's `ConfirmEmailRequest`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct ConfirmEmailRequest {
    pub username: String,
    pub password: String,
    pub code: String,
}

/// The server's `ConfirmEmailResult`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct ConfirmEmailResult {
    pub status: String,
}

/// The server's `ConfirmEmailSessionRequest`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct ConfirmEmailSessionRequest {
    pub code: String,
}

/// The server's `CatalogCreditsOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct Credits {
    #[serde(default)]
    pub cast: Vec<Cast>,
    #[serde(default)]
    pub crew: Vec<Crew>,
    #[serde(default)]
    pub directors: Vec<Person>,
    #[serde(default)]
    pub director_role: String,
}

/// The server's `CatalogCrewOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct Crew {
    pub id: i64,
    pub name: String,
    pub profile_url: Option<String>,
    #[serde(default)]
    pub character: String,
    #[serde(default)]
    pub department: String,
}

/// The server's `CropBox`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct CropBox {
    pub x: f64,
    pub y: f64,
    pub w: f64,
    pub h: f64,
}

/// The server's `CustomPosterSet`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct CustomPosterSet {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub image_b64: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub artwork_id: Option<String>,
}

/// The server's `DateOrigin`.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum DateOrigin {
    #[serde(rename = "marked")]
    Marked,
    #[serde(rename = "bulk")]
    Bulk,
    #[serde(rename = "edited")]
    Edited,
    #[serde(rename = "imported")]
    Imported,
    #[serde(rename = "assumed")]
    Assumed,
}

impl DateOrigin {
    /// All of them, in the server's order.
    pub const ALL: [Self; 5] = [
        Self::Marked,
        Self::Bulk,
        Self::Edited,
        Self::Imported,
        Self::Assumed,
    ];

    /// The server's word for it.
    #[must_use]
    pub const fn wire(self) -> &'static str {
        match self {
            Self::Marked => "marked",
            Self::Bulk => "bulk",
            Self::Edited => "edited",
            Self::Imported => "imported",
            Self::Assumed => "assumed",
        }
    }
}

/// The server's `CatalogDetailsOut`.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Details {
    pub id: i64,
    #[serde(rename = "type")]
    pub kind: CatalogKind,
    pub title: String,
    pub year: Option<i32>,
    pub poster_url: Option<String>,
    pub overview: Option<String>,
    #[serde(default)]
    pub authors: Vec<BookAuthor>,
    pub page_count: Option<i32>,
    pub vote_average: Option<i32>,
    #[serde(default)]
    pub vote_count: i32,
    pub original_title: Option<String>,
    pub runtime_minutes: Option<i32>,
    pub total_episodes: Option<i32>,
    pub total_seasons: Option<i32>,
    #[serde(default)]
    pub genres: Vec<String>,
    pub backdrop_url: Option<String>,
    pub tagline: Option<String>,
    pub show_status: Option<String>,
    pub last_air_year: Option<i32>,
    pub seasons: Option<Vec<Season>>,
    pub release_date: Option<String>,
}

/// The server's `DiaryEntryOut`.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct DiaryEntry {
    #[serde(rename = "type")]
    pub kind: DiaryKind,
    pub item_id: i64,
    pub title_id: i64,
    pub media_type: Kind,
    pub title: String,
    pub poster_url: Option<String>,
    pub watched_at: Timestamp,
    pub utc_offset_minutes: Option<i32>,
    #[serde(default, deserialize_with = "known")]
    pub date_origin: Option<DateOrigin>,
    #[serde(default, deserialize_with = "known")]
    pub screen: Option<WatchScreen>,
    pub provider_id: Option<i64>,
    pub rating: Option<i32>,
    pub season: Option<i32>,
    pub episode: Option<i32>,
    pub episode_name: Option<String>,
}

/// The server's `EditionOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct Edition {
    pub edition_id: i64,
    pub isbn_13: Option<String>,
    pub isbn_10: Option<String>,
    pub page_count: Option<i32>,
    pub publisher: Option<String>,
    pub publish_year: Option<i32>,
    pub language: Option<String>,
    pub poster_url: Option<String>,
}

/// The server's `EditionSource`.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum EditionSource {
    #[serde(rename = "guess")]
    Guess,
    #[serde(rename = "picked")]
    Picked,
    #[serde(rename = "isbn")]
    Isbn,
}

impl EditionSource {
    /// All of them, in the server's order.
    pub const ALL: [Self; 3] = [Self::Guess, Self::Picked, Self::Isbn];

    /// The server's word for it.
    #[must_use]
    pub const fn wire(self) -> &'static str {
        match self {
            Self::Guess => "guess",
            Self::Picked => "picked",
            Self::Isbn => "isbn",
        }
    }
}

/// The server's `LibraryEntryOut`.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Entry {
    pub id: i64,
    pub media_type: Kind,
    pub title: String,
    pub display_title: String,
    pub original_title: Option<String>,
    pub year: Option<i32>,
    pub poster_url: Option<String>,
    pub custom_poster_url: Option<String>,
    pub custom_poster_artwork_id: Option<String>,
    pub backdrop_url: Option<String>,
    pub custom_backdrop_url: Option<String>,
    pub custom_backdrop_artwork_id: Option<String>,
    pub title_id: Option<i64>,
    pub runtime_minutes: Option<i32>,
    pub total_episodes: Option<i32>,
    pub total_seasons: Option<i32>,
    #[serde(default)]
    pub genres: Vec<String>,
    pub overview: Option<String>,
    pub tagline: Option<String>,
    pub show_status: Option<String>,
    pub release_date: Option<Date>,
    pub url: Option<String>,
    pub status: Status,
    pub rating: Option<i32>,
    pub notes: Option<String>,
    pub current_season: Option<i32>,
    pub current_episode: Option<i32>,
    pub current_episode_name: Option<String>,
    pub current_season_total_episodes: Option<i32>,
    pub next_season: Option<i32>,
    pub next_episode: Option<i32>,
    pub next_episode_name: Option<String>,
    pub next_season_total_episodes: Option<i32>,
    pub episodes_watched: i32,
    pub episodes_aired: Option<i32>,
    pub episodes_left: Option<i32>,
    pub page_count: Option<i32>,
    #[serde(default)]
    pub authors: Vec<Author>,
    #[serde(default)]
    pub pages_read: i32,
    pub edition_pages: Option<i32>,
    pub pages_total: Option<i32>,
    pub progress_percent: Option<i32>,
    pub edition: Option<Edition>,
    #[serde(default, deserialize_with = "known")]
    pub edition_source: Option<EditionSource>,
    pub is_favorite: bool,
    pub created_at: Timestamp,
    pub updated_at: Timestamp,
    pub last_watched_at: Option<Timestamp>,
    pub next_air_date: Option<Date>,
    #[serde(default)]
    pub next_leaked: bool,
}

/// The server's `LibraryEntryUpdate`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct EntryChange {
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "sent"
    )]
    pub title_id: Option<Option<i64>>,
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "sent"
    )]
    pub url: Option<Option<String>>,
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "sent"
    )]
    pub status: Option<Option<Status>>,
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "sent"
    )]
    pub rating: Option<Option<i32>>,
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "sent"
    )]
    pub notes: Option<Option<String>>,
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "sent"
    )]
    pub current_season: Option<Option<i32>>,
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "sent"
    )]
    pub current_episode: Option<Option<i32>>,
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "sent"
    )]
    pub episodes_watched: Option<Option<i32>>,
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "sent"
    )]
    pub pages_read: Option<Option<i32>>,
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "sent"
    )]
    pub edition_pages: Option<Option<i32>>,
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "sent"
    )]
    pub edition_id: Option<Option<i64>>,
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "sent"
    )]
    pub isbn: Option<Option<String>>,
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "sent"
    )]
    pub is_favorite: Option<Option<bool>>,
}

/// The server's `CatalogEpisodeOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct Episode {
    pub season: i32,
    pub episode: i32,
    pub name: String,
    pub air_date: Option<String>,
    pub runtime: Option<i32>,
    #[serde(default)]
    pub overview: String,
    pub still_url: Option<String>,
    pub vote_average: Option<i32>,
    #[serde(default)]
    pub vote_count: i32,
    #[serde(default)]
    pub guest_stars: Vec<GuestStar>,
    pub leaked_at: Option<Timestamp>,
}

/// The server's `EpisodeBulk`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct EpisodeBulk {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub watched_at: Option<Timestamp>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub utc_offset_minutes: Option<i32>,
    pub season: i32,
    pub episodes: Vec<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub watched: Option<bool>,
}

/// The server's `EpisodeCustomStillOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct EpisodeCustomStill {
    pub season: i32,
    pub episode: i32,
    pub still_url: String,
    pub still_artwork_id: Option<String>,
}

/// The server's `EpisodeRatingOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct EpisodeRating {
    pub season: i32,
    pub episode: i32,
    pub average: i32,
    pub count: i32,
}

/// The server's `EpisodeSet`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct EpisodeSet {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub watched_at: Option<Timestamp>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub utc_offset_minutes: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub watched: Option<bool>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub rating: Option<i32>,
}

/// The server's `EpisodeStillOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct EpisodeStill {
    pub still_url: Option<String>,
    pub still_artwork_id: Option<String>,
}

/// The server's `ExportRequestedOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct ExportRequested {
    pub status: String,
}

/// The server's `ExportStatusOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct ExportStatus {
    pub state: String,
    pub error: Option<String>,
}

/// The server's `FeedEntryOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct FeedEntry {
    pub user_id: i64,
    pub username: String,
    pub badge: Option<String>,
    pub ring_color: Option<String>,
    pub name_color: Option<String>,
    pub background: Option<String>,
    #[serde(default)]
    pub is_reviewer: bool,
    #[serde(default)]
    pub is_tester: bool,
    pub item_id: i64,
    pub title_id: i64,
    pub media_type: String,
    pub title: String,
    pub year: Option<i32>,
    pub poster_url: Option<String>,
    pub status: String,
    pub rating: Option<i32>,
    #[serde(default)]
    pub episodes_watched: i32,
    pub total_episodes: Option<i32>,
    pub episodes_aired: Option<i32>,
    pub episodes_left: Option<i32>,
    #[serde(default)]
    pub pages_read: i32,
    pub page_count: Option<i32>,
    pub updated_at: Timestamp,
}

/// The server's `CatalogResultOut`.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Found {
    pub id: i64,
    #[serde(rename = "type")]
    pub kind: CatalogKind,
    pub title: String,
    pub year: Option<i32>,
    pub poster_url: Option<String>,
    pub overview: Option<String>,
    #[serde(default)]
    pub authors: Vec<BookAuthor>,
    pub page_count: Option<i32>,
    pub vote_average: Option<i32>,
    #[serde(default)]
    pub vote_count: i32,
}

/// The server's `GenreCountOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct GenreCount {
    pub genre: String,
    pub count: i32,
}

/// The server's `CatalogGuestStarOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct GuestStar {
    pub id: i64,
    pub name: String,
    pub profile_url: Option<String>,
    #[serde(default)]
    pub character: String,
}

/// The server's `HealthOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct Health {
    pub status: String,
}

/// The server's `ImportSourceOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct ImportSource {
    pub kind: String,
    pub label: String,
}

/// The server's `ImportStartedOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct ImportStarted {
    pub status: String,
    pub kind: String,
}

/// The server's `ImportStatusOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct ImportStatus {
    pub stage: String,
    pub finished: bool,
    pub error: Option<String>,
    pub summary: Option<BTreeMap<String, serde_json::Value>>,
    pub done: i32,
    pub total: i32,
    pub kind: Option<String>,
}

/// The server's `IsbnLookupOut`.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct IsbnLookup {
    pub title: Details,
    pub edition: Edition,
}

/// The server's `MediaType`.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum Kind {
    #[serde(rename = "film")]
    Film,
    #[serde(rename = "tv_show")]
    TvShow,
    #[serde(rename = "book")]
    Book,
    /// One a newer server has.
    #[serde(other)]
    Unknown,
}

impl Kind {
    /// All of them this app knows, in the server's order.
    pub const ALL: [Self; 3] = [Self::Film, Self::TvShow, Self::Book];

    /// The server's word for it.
    #[must_use]
    pub const fn wire(self) -> &'static str {
        match self {
            Self::Film => "film",
            Self::TvShow => "tv_show",
            Self::Book => "book",
            Self::Unknown => "unknown",
        }
    }
}

/// The server's `ListCreate`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct ListCreate {
    pub name: String,
}

/// The server's `ListDetailOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct ListDetail {
    pub id: i64,
    pub name: String,
    pub item_count: i32,
    pub created_at: Timestamp,
    pub updated_at: Timestamp,
    #[serde(default)]
    pub items: Vec<ListItem>,
}

/// The server's `ListItemOut`.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ListItem {
    pub id: i64,
    pub title_id: i64,
    pub media_type: Kind,
    pub title: String,
    pub poster_url: Option<String>,
    pub position: i32,
}

/// The server's `ListItemCreate`.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ListItemCreate {
    pub media_type: Kind,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub title_id: Option<i64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub title: Option<String>,
}

/// The server's `ListItemReorder`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct ListItemReorder {
    pub item_ids: Vec<i64>,
}

/// The server's `ListUpdate`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct ListUpdate {
    pub name: String,
}

/// The server's `LoginCodeRequest`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct LoginCodeRequest {
    pub challenge: String,
    pub code: String,
}

/// The server's `MediaKeyOut`.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct MediaKey {
    pub media_type: Kind,
    pub title_id: Option<i64>,
    pub title: String,
    pub url: Option<String>,
    pub entry_id: Option<i64>,
    pub status: Option<Status>,
    pub episodes_aired: Option<i32>,
    pub episodes_left: Option<i32>,
    pub pages_read: Option<i32>,
    pub pages_total: Option<i32>,
}

/// The server's `MostWatchedShowOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct MostWatchedShow {
    pub title: String,
    pub episodes: i32,
    pub minutes: i32,
    pub poster_url: Option<String>,
}

/// The server's `MyBadgeOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct MyBadge {
    pub id: i64,
    pub code: String,
    pub tier: i32,
    pub count: i32,
    pub earned_at: Timestamp,
    pub title: Option<BadgeTitle>,
    pub rank: Option<i32>,
    pub days: Option<i32>,
    pub top_tier: Option<i32>,
    #[serde(default)]
    pub is_complete: bool,
    pub seen: bool,
    #[serde(default)]
    pub most_watched: Vec<i32>,
}

/// The server's `MyBadgeShelfOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct MyBadgeShelf {
    pub badges: Vec<MyBadge>,
    pub streak: Streak,
}

/// The server's `LibraryEntryCreate`.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct NewEntry {
    pub media_type: Kind,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub title_id: Option<i64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub title: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub year: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub poster_url: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub runtime_minutes: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub total_episodes: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub genres: Option<Vec<String>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub page_count: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub authors: Option<Vec<AuthorIn>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub url: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub status: Option<Status>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub rating: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub notes: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub current_season: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub current_episode: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub episodes_watched: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub pages_read: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub edition_pages: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub edition_id: Option<i64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub isbn: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub language: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub is_favorite: Option<bool>,
}

/// The server's `NotificationOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct Notification {
    pub id: i64,
    pub kind: String,
    pub title: String,
    pub body: String,
    pub media_item_id: Option<i64>,
    pub season: Option<i32>,
    pub episode: Option<i32>,
    pub read: bool,
    pub created_at: Timestamp,
}

/// The server's `PaletteOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct Palette {
    pub colors: Vec<String>,
}

/// The server's `PasswordChange`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct PasswordChange {
    pub current_password: String,
    pub new_password: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub code: Option<String>,
}

/// The server's `CatalogPersonOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct Person {
    pub id: i64,
    pub name: String,
    pub profile_url: Option<String>,
}

/// The server's `PremiumStyleUpdate`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct PremiumStyle {
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "sent"
    )]
    pub ring_color: Option<Option<String>>,
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "sent"
    )]
    pub name_color: Option<Option<String>>,
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "sent"
    )]
    pub home_season_color: Option<Option<String>>,
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "sent"
    )]
    pub home_series_color: Option<Option<String>>,
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "sent"
    )]
    pub countdown_colors: Option<Option<BTreeMap<String, Option<String>>>>,
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "sent"
    )]
    pub status_colors: Option<Option<BTreeMap<String, Option<String>>>>,
}

/// The server's `ProfileUpdate`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct ProfileUpdate {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub username: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub email: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub language: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub avatar_b64: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub background_b64: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub avatar_crop: Option<CropBox>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub background_crop: Option<CropBox>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub theme: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub show_original_titles: Option<bool>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub home_hero_enabled: Option<bool>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub home_on_launch: Option<bool>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub home_progress_style: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub episode_label_style: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub has_seen_welcome: Option<bool>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub current_password: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub code: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub shows_leaks: Option<bool>,
}

/// The server's `PublicUserOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct PublicUser {
    pub id: i64,
    pub username: String,
    pub avatar: Option<String>,
    pub badge: Option<String>,
    pub ring_color: Option<String>,
    pub name_color: Option<String>,
    pub background: Option<String>,
    #[serde(default)]
    pub is_reviewer: bool,
    #[serde(default)]
    pub is_tester: bool,
    pub created_at: Timestamp,
    #[serde(default)]
    pub followers: i32,
    #[serde(default)]
    pub following: i32,
    #[serde(default)]
    pub items: i32,
    #[serde(default)]
    pub total_watch_minutes: i32,
    #[serde(default)]
    pub is_following: bool,
    #[serde(default)]
    pub is_me: bool,
    #[serde(default)]
    pub reported_by_me: bool,
}

/// The server's `RankingOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct Ranking {
    pub metric: String,
    pub label: String,
    pub unit: String,
    pub rank: i32,
    pub total_users: i32,
    pub value: i32,
    pub percentile: Option<f64>,
    pub metrics: Vec<RankingMetric>,
}

/// The server's `RankingMetricOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct RankingMetric {
    pub key: String,
    pub label: String,
    pub unit: String,
}

/// The server's `TitleRatingOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct Ratings {
    pub average: Option<i32>,
    pub count: i32,
}

/// The server's `RatingsBatchRequest`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct RatingsBatchRequest {
    pub title_ids: Vec<i64>,
}

/// The server's `RatingsSummaryOut`.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct RatingsSummary {
    pub overall_rating: Option<i32>,
    pub episode_avg: Option<i32>,
    pub combined_score: Option<i32>,
    pub rated_episodes: i32,
    pub rewatch_count: i32,
    pub item_status: Status,
    pub item_episodes_watched: i32,
    pub item_current_season: Option<i32>,
    pub item_current_episode: Option<i32>,
    #[serde(default)]
    pub season_completed: bool,
}

/// The server's `RecoveryCodes`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct RecoveryCodes {
    pub recovery_codes: Vec<String>,
}

/// The server's `UserCreate`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct Registration {
    pub username: String,
    pub email: String,
    pub password: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub invite_code: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub turnstile_token: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub accepts_terms: Option<bool>,
}

/// The server's `RegistrationStatus`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct RegistrationStatus {
    pub registration_open: bool,
    pub invite_only: bool,
    pub turnstile_site_key: Option<String>,
    pub email_confirmation_enabled: bool,
}

/// The server's `ReportCreate`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct ReportCreate {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub reason: Option<String>,
}

/// The server's `ResendConfirmationRequest`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct ResendConfirmationRequest {
    pub username: String,
    pub password: String,
}

/// The server's `ReviewOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct Review {
    pub id: i64,
    pub title_id: i64,
    pub user_id: i64,
    pub username: String,
    pub avatar: Option<String>,
    pub badge: Option<String>,
    pub ring_color: Option<String>,
    pub name_color: Option<String>,
    pub background: Option<String>,
    #[serde(default)]
    pub is_reviewer: bool,
    #[serde(default)]
    pub is_tester: bool,
    pub text: String,
    pub rating: i32,
    pub created_at: Timestamp,
    pub updated_at: Timestamp,
    pub mine: bool,
    #[serde(default)]
    pub likes: i32,
    #[serde(default)]
    pub dislikes: i32,
    #[serde(default)]
    pub liked_by_me: bool,
    #[serde(default)]
    pub disliked_by_me: bool,
    #[serde(default)]
    pub reported_by_me: bool,
}

/// The server's `ReviewCreate`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct ReviewCreate {
    pub text: String,
    pub rating: i32,
}

/// The server's `ReviewUpdate`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct ReviewUpdate {
    pub text: String,
    pub rating: i32,
}

/// The server's `RewatchCreate`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct RewatchCreate {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub watched_at: Option<Timestamp>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub utc_offset_minutes: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub season: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub episode: Option<i32>,
}

/// The server's `RootOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct Root {
    pub status: String,
    pub message: String,
    pub version: String,
}

/// The server's `CatalogSeasonSummaryOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct Season {
    pub season: i32,
    pub name: String,
    #[serde(default)]
    pub episode_count: i32,
    pub air_date: Option<String>,
}

/// The server's `SeasonRatingOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct SeasonRating {
    pub season: i32,
    pub rating: i32,
}

/// The server's `SeasonRatingSet`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct SeasonRatingSet {
    pub rating: i32,
}

/// The server's `SetUpBegin`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct SetUpBegin {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub current_password: Option<String>,
}

/// The server's `StatsOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct Stats {
    pub total_watch_minutes: i32,
    pub film_minutes: i32,
    pub tv_minutes: i32,
    pub films_watched: i32,
    pub episodes_watched: i32,
    pub shows_completed: i32,
    pub shows_watching: i32,
    pub total_items: i32,
    pub favorites: i32,
    #[serde(default)]
    pub books_read: i32,
    #[serde(default)]
    pub books_reading: i32,
    #[serde(default)]
    pub pages_read: i32,
    pub avg_rating: Option<i32>,
    pub rating_distribution: BTreeMap<String, i32>,
    pub episodes_last_7_days: i32,
    pub episodes_last_30_days: i32,
    pub current_streak_days: i32,
    pub longest_streak_days: i32,
    pub most_active_day: Option<String>,
    pub activity_by_weekday: BTreeMap<String, i32>,
    pub most_watched_shows: Vec<MostWatchedShow>,
    pub by_status: BTreeMap<String, i32>,
    pub by_type: BTreeMap<String, i32>,
    pub top_genres: Vec<GenreCount>,
}

/// The server's `WatchStatus`.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum Status {
    #[serde(rename = "want_to_watch")]
    WantToWatch,
    #[serde(rename = "watching")]
    Watching,
    #[serde(rename = "paused")]
    Paused,
    #[serde(rename = "completed")]
    Completed,
    #[serde(rename = "dropped")]
    Dropped,
    /// One a newer server has.
    #[serde(other)]
    Unknown,
}

impl Status {
    /// All of them this app knows, in the server's order.
    pub const ALL: [Self; 5] = [
        Self::WantToWatch,
        Self::Watching,
        Self::Paused,
        Self::Completed,
        Self::Dropped,
    ];

    /// The server's word for it.
    #[must_use]
    pub const fn wire(self) -> &'static str {
        match self {
            Self::WantToWatch => "want_to_watch",
            Self::Watching => "watching",
            Self::Paused => "paused",
            Self::Completed => "completed",
            Self::Dropped => "dropped",
            Self::Unknown => "unknown",
        }
    }
}

/// The server's `StatusChangeOut`.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct StatusChange {
    pub status: Status,
    pub changed_at: Option<Timestamp>,
}

/// The server's `StreakOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct Streak {
    pub current: i32,
    pub longest: i32,
}

/// The server's `StreamingProviderOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct StreamingProvider {
    pub id: i64,
    pub name: String,
    pub logo_url: Option<String>,
    pub own: Option<String>,
}

/// The server's `Subject`.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum Subject {
    #[serde(rename = "none")]
    None,
    #[serde(rename = "title")]
    Title,
}

impl Subject {
    /// All of them, in the server's order.
    pub const ALL: [Self; 2] = [Self::None, Self::Title];

    /// The server's word for it.
    #[must_use]
    pub const fn wire(self) -> &'static str {
        match self {
            Self::None => "none",
            Self::Title => "title",
        }
    }
}

/// The server's `ListOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct TitleList {
    pub id: i64,
    pub name: String,
    pub item_count: i32,
    pub created_at: Timestamp,
    pub updated_at: Timestamp,
}

/// The server's `Token`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct Token {
    pub access_token: String,
    pub token_type: String,
}

/// The server's `TurnstileSession`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct TurnstileSession {
    pub session_id: String,
    pub site_key: String,
}

/// The server's `TurnstileTokenStatus`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct TurnstileTokenStatus {
    pub token: Option<String>,
}

/// The server's `UndoRewatchOut`.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct UndoRewatch {
    pub overall_rating: Option<i32>,
    pub episode_avg: Option<i32>,
    pub combined_score: Option<i32>,
    pub rated_episodes: i32,
    pub rewatch_count: i32,
    pub item_status: Status,
    pub item_episodes_watched: i32,
    pub item_current_season: Option<i32>,
    pub item_current_episode: Option<i32>,
    #[serde(default)]
    pub season_completed: bool,
    pub rating_cleared: bool,
}

/// The server's `UnreadCountOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct UnreadCount {
    pub count: i32,
}

/// The server's `UpcomingItemOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct UpcomingItem {
    pub item_id: i64,
    pub title_id: i64,
    pub media_type: String,
    pub title: String,
    pub poster_url: Option<String>,
    pub date: String,
    pub days_until: i32,
    pub season: Option<i32>,
    pub episode: Option<i32>,
    pub episode_name: Option<String>,
}

/// The server's `UserOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct User {
    pub id: i64,
    pub username: String,
    pub email: String,
    pub language: String,
    pub avatar: Option<String>,
    pub created_at: Timestamp,
    pub premium_until: Option<Timestamp>,
    #[serde(default)]
    pub is_premium: bool,
    #[serde(default)]
    pub email_confirmed: bool,
    pub pending_email: Option<String>,
    #[serde(default)]
    pub email_confirmation_bypassed: bool,
    pub grace_days_remaining: Option<i32>,
    pub deletion_requested_at: Option<Timestamp>,
    pub deletion_grace_days_remaining: Option<i32>,
    #[serde(default)]
    pub verified: bool,
    #[serde(default)]
    pub verification_requested: bool,
    #[serde(default)]
    pub can_review: bool,
    #[serde(default)]
    pub is_reviewer: bool,
    #[serde(default)]
    pub is_tester: bool,
    pub badge: Option<String>,
    pub ring_color: Option<String>,
    pub name_color: Option<String>,
    pub background: Option<String>,
    pub theme: String,
    #[serde(default)]
    pub show_original_titles: bool,
    pub home_hero_enabled: bool,
    pub home_on_launch: bool,
    pub home_progress_style: String,
    pub home_season_color: Option<String>,
    pub home_series_color: Option<String>,
    pub countdown_colors: Option<BTreeMap<String, String>>,
    pub status_colors: Option<BTreeMap<String, String>>,
    pub episode_label_style: String,
    #[serde(default)]
    pub has_seen_welcome: bool,
    #[serde(default)]
    pub authenticator_enabled: bool,
    pub shows_leaks: Option<bool>,
}

/// The server's `UsernameAvailability`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct UsernameAvailability {
    pub available: bool,
    #[serde(default, deserialize_with = "known")]
    pub reason: Option<NameProblem>,
    pub message: Option<String>,
}

/// The server's `WatchDateEdit`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct WatchDateEdit {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub season: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub episode: Option<i32>,
    pub watched_at: Timestamp,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub utc_offset_minutes: Option<i32>,
}

/// The server's `WatchEventOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct WatchEvent {
    pub id: i64,
    pub watched_at: Timestamp,
    pub rating: Option<i32>,
    pub is_initial: bool,
    pub utc_offset_minutes: Option<i32>,
    #[serde(default, deserialize_with = "known")]
    pub date_origin: Option<DateOrigin>,
    #[serde(default, deserialize_with = "known")]
    pub screen: Option<WatchScreen>,
    pub provider_id: Option<i64>,
}

/// The server's `WatchEventDateEdit`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct WatchEventDateEdit {
    pub watched_at: Timestamp,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub utc_offset_minutes: Option<i32>,
}

/// The server's `WatchEventRatingUpdate`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct WatchEventRatingUpdate {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub rating: Option<i32>,
}

/// The server's `WatchPlaceEdit`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct WatchPlaceEdit {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub screen: Option<WatchScreen>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub provider_id: Option<i64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub season: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub episode: Option<i32>,
}

/// The server's `WatchPlaceSet`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct WatchPlaceSet {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub screen: Option<WatchScreen>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub provider_id: Option<i64>,
}

/// The server's `WatchScreen`.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum WatchScreen {
    #[serde(rename = "tv")]
    Tv,
    #[serde(rename = "computer")]
    Computer,
    #[serde(rename = "tablet")]
    Tablet,
    #[serde(rename = "phone")]
    Phone,
    #[serde(rename = "cinema")]
    Cinema,
}

impl WatchScreen {
    /// All of them, in the server's order.
    pub const ALL: [Self; 5] = [
        Self::Tv,
        Self::Computer,
        Self::Tablet,
        Self::Phone,
        Self::Cinema,
    ];

    /// The server's word for it.
    #[must_use]
    pub const fn wire(self) -> &'static str {
        match self {
            Self::Tv => "tv",
            Self::Computer => "computer",
            Self::Tablet => "tablet",
            Self::Phone => "phone",
            Self::Cinema => "cinema",
        }
    }
}

/// The server's `EpisodeListOut`.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct Watched {
    pub overall_rating: Option<i32>,
    pub episode_avg: Option<i32>,
    pub combined_score: Option<i32>,
    pub rated_episodes: i32,
    pub rewatch_count: i32,
    pub item_status: Status,
    pub item_episodes_watched: i32,
    pub item_current_season: Option<i32>,
    pub item_current_episode: Option<i32>,
    #[serde(default)]
    pub season_completed: bool,
    #[serde(default)]
    pub watched: Vec<WatchedEpisode>,
    #[serde(default)]
    pub custom_stills: Vec<EpisodeCustomStill>,
    #[serde(default)]
    pub season_ratings: Vec<SeasonRating>,
    #[serde(default)]
    pub completed_seasons: Vec<i32>,
}

/// The server's `EpisodeWatchOut`.
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct WatchedEpisode {
    pub season: i32,
    pub episode: i32,
    pub rating: Option<i32>,
    pub rewatch_count: i32,
    pub watched_at: Option<Timestamp>,
    pub utc_offset_minutes: Option<i32>,
    #[serde(default, deserialize_with = "known")]
    pub screen: Option<WatchScreen>,
    pub provider_id: Option<i64>,
}

/// A field's words.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum DiaryKind {
    #[serde(rename = "film")]
    Film,
    #[serde(rename = "episode")]
    Episode,
    #[serde(rename = "book")]
    Book,
    /// One a newer server has.
    #[serde(other)]
    Unknown,
}

impl DiaryKind {
    /// All of them this app knows, in the server's order.
    pub const ALL: [Self; 3] = [Self::Film, Self::Episode, Self::Book];

    /// The server's word for it.
    #[must_use]
    pub const fn wire(self) -> &'static str {
        match self {
            Self::Film => "film",
            Self::Episode => "episode",
            Self::Book => "book",
            Self::Unknown => "unknown",
        }
    }
}

/// A field's words.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum NameProblem {
    #[serde(rename = "taken")]
    Taken,
    #[serde(rename = "invalid")]
    Invalid,
}

impl NameProblem {
    /// All of them, in the server's order.
    pub const ALL: [Self; 2] = [Self::Taken, Self::Invalid];

    /// The server's word for it.
    #[must_use]
    pub const fn wire(self) -> &'static str {
        match self {
            Self::Taken => "taken",
            Self::Invalid => "invalid",
        }
    }
}
