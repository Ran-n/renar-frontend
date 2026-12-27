/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:30.798583
+ Revised: 	2026/12/27 06:01:47.659154
*/

//! The pictures a title's page shares: the title's own card, a season's, an episode's, and the grid of a series'
//! grades. Each says what the page says, and is drawn elsewhere.

use std::collections::BTreeMap;
use std::rc::Rc;

use dioxus::prelude::*;
use futures_util::future::join;
use renar_model_api::{Details, Episode, Ratings};
use renar_platform_api::{Api, ApiError, EpisodeRef};
use renar_ui_home::wording::media::kind_label;
use renar_ui_share::wording::{
    day_text, episode_air, episode_grade, episodes_text, grades_grid, season_run, show_facts,
    show_status, title_grade,
};
use renar_ui_share::{
    About, GridCard, Paths, SeasonCard, TitleCard, share_grid, share_season, share_title,
};
use renar_ui_shared::Symbol;
use renar_ui_watch::today;

use crate::page::{Page, words};

/// Whose grades the grid shows, picked when it is shared.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum GradeSource {
    /// The reader's own; only for a series of their library.
    Own,
    Renar,
    Tmdb,
}

impl GradeSource {
    pub const ALL: [Self; 3] = [Self::Own, Self::Renar, Self::Tmdb];

    /// Its name, a text to translate, which the card carries too.
    pub const fn label(self) -> &'static str {
        match self {
            Self::Own => "My grades",
            Self::Renar => "Renar average",
            Self::Tmdb => "TMDB average",
        }
    }

    pub const fn symbol(self) -> Symbol {
        match self {
            Self::Own => Symbol::Person,
            Self::Renar => Symbol::People,
            Self::Tmdb => Symbol::World,
        }
    }
}

/// What the server answered, or nothing with a warning; a session that ended leads to signing in.
fn heard<T>(answer: Result<T, ApiError>, what: &'static str) -> Option<T> {
    answer
        .inspect_err(|error| {
            if !renar_ui_auth::ended(error) {
                tracing::warn!(%error, what, "something for a share card couldn't be loaded");
            }
        })
        .ok()
}

/// A grade as the page shows it: within 1 to 100, whatever an import left.
fn clamped(grade: Option<i32>) -> Option<i32> {
    grade.map(|grade| grade.clamp(1, 100))
}

impl Page {
    fn known(self) -> Option<Rc<Details>> {
        self.details.peek().came().cloned()
    }

    /// The poster and the backdrop the page shows: the reader's own choice first.
    fn pictures(self) -> Paths {
        let (entry, details) = (self.entry.peek(), self.known());
        let entry = entry.as_ref();
        let poster = entry.and_then(|entry| entry.poster_url.clone());
        let poster = poster.or_else(|| self.opening.peek().poster.clone());
        let backdrop = entry.and_then(|entry| entry.backdrop_url.clone());
        let details = details.as_deref();
        Paths {
            poster: poster.or_else(|| details.and_then(|details| details.poster_url.clone())),
            backdrop: backdrop.or_else(|| details.and_then(|details| details.backdrop_url.clone())),
        }
    }

    /// What the share sheet has to know of the title, whose pictures are at `paths`.
    fn about(self, details: Option<&Details>, paths: Paths) -> About {
        let entry = self.entry.peek();
        let own = entry
            .as_ref()
            .and_then(|entry| entry.original_title.clone());
        let original = own.or_else(|| details.and_then(|details| details.original_title.clone()));
        About {
            paths,
            title_id: self.title_id(),
            original: original.filter(|name| !name.is_empty()),
        }
    }

    /// Whether the series goes on, as `details` or else the reader's entry says.
    fn status(self, details: Option<&Details>) -> Option<(String, bool)> {
        let entry = self.entry.peek();
        let state = details.and_then(|details| details.show_status.clone());
        let state = state.or_else(|| entry.as_ref().and_then(|entry| entry.show_status.clone()));
        let last_year = details.and_then(|details| details.last_air_year);
        show_status(state.as_deref(), last_year, words().lang())
    }

    /// Shares the title's card. Its grade is the average of Renar's readers or else the catalog's, asked for now;
    /// the reader's own takes its place when they chose that.
    pub fn share(self) {
        self.run(async move {
            let lang = words().lang();
            let average = consume_context::<Api>().ratings(&self.reference()).await;
            let average = heard(average, "a title's ratings").and_then(|ratings| ratings.average);
            let details = self.known();
            let details = details.as_deref();
            let counts = (
                details.and_then(|details| details.total_seasons),
                details.and_then(|details| details.total_episodes),
            );
            let (extra_meta, show_ended) = show_facts(counts, self.status(details), lang);
            let grade = title_grade(average, details.and_then(|details| details.vote_average));
            let entry = self.entry.peek().clone();
            let year = entry.as_ref().and_then(|entry| entry.year);
            let year = year.or(details.and_then(|details| details.year));
            let card = TitleCard {
                title: self.shown_name(),
                year: year.map(|year| year.to_string()),
                rating: grade.value,
                rating_source: grade.source,
                kind: Some(lang.tr(kind_label(self.kind())).to_owned()),
                extra_meta,
                show_ended,
                ..TitleCard::default()
            };
            let own = clamped(entry.and_then(|entry| entry.rating));
            share_title(card, self.about(details, self.pictures()), own);
        });
    }

    /// Shares the card of the season that is open. Its days and its status come from its episodes: without them a
    /// card would be wrong, so none is shared and the reader is told.
    pub fn share_season(self) {
        let Some(season) = *self.season.peek() else {
            return;
        };
        let details = self.known();
        let seasons = details
            .as_deref()
            .and_then(|details| details.seasons.as_ref());
        let Some(info) =
            seasons.and_then(|seasons| seasons.iter().find(|info| info.season == season))
        else {
            return;
        };
        let (name, count) = (info.name.clone(), info.episode_count);
        self.run(async move {
            let lang = words().lang();
            let loaded = self.all_of([season]).await;
            let Some(episodes) = loaded.into_iter().find_map(|(_, episodes)| episodes) else {
                return self.warn(lang.tr("Could not load episodes"));
            };
            let days = episodes.iter().map(|episode| episode.air_date.as_deref());
            let run = season_run(days, today(), lang);
            let card = SeasonCard {
                // seasons only ever belong to a series, so the kind of title leads
                season_label: lang.tr("TV Show · Season").to_owned(),
                show_title: self.shown_name(),
                show_status: self.status(details.as_deref()),
                season_title: name,
                meta: Some(episodes_text(count, lang)),
                extra_meta: run
                    .iter()
                    .flat_map(|(days, status, _)| [days.clone(), status.clone()])
                    .collect(),
                season_status: run.map(|(_, _, air)| air),
                rating: self.season_grade(season),
                ..SeasonCard::default()
            };
            share_season(card, self.about(details.as_deref(), self.pictures()));
        });
    }

    /// The grade of `season`, once it has one.
    fn season_grade(self, season: i32) -> Option<i32> {
        let history = self.history.peek();
        history.came()?.grades.get(&season).copied()
    }

    /// The grades of `source` for every episode that has one, by season and number.
    async fn grades(
        self,
        source: GradeSource,
        seasons: &[(i32, Vec<Rc<Episode>>)],
    ) -> Option<BTreeMap<(i32, i32), i32>> {
        let api = consume_context::<Api>();
        Some(match source {
            GradeSource::Tmdb => {
                let episodes = seasons.iter().flat_map(|(_, episodes)| episodes);
                // the catalog sends 0 for "nobody voted"
                let graded = episodes.filter_map(|episode| {
                    let grade = episode.vote_average.filter(|&grade| grade != 0)?;
                    Some(((episode.season, episode.episode), grade))
                });
                graded.collect()
            }
            GradeSource::Renar => {
                let ratings = heard(
                    api.all_episode_ratings(self.title_id()?).await,
                    "a series' ratings",
                )?;
                let graded = ratings
                    .into_iter()
                    .map(|rating| ((rating.season, rating.episode), rating.average));
                graded.collect()
            }
            GradeSource::Own => {
                let watched = heard(api.watched(self.entry_id()?).await, "the reader's grades")?;
                let graded = watched.watched.into_iter();
                graded
                    .filter_map(|seen| Some(((seen.season, seen.episode), seen.rating?)))
                    .collect()
            }
        })
    }

    /// Shares the grid of the series' grades from `source`. A grid with a season missing would misrepresent the
    /// series, so a season that can't be loaded fails the card.
    pub fn share_grades(self, source: GradeSource) {
        let details = self.known();
        let numbers: Vec<i32> = details
            .as_deref()
            .and_then(|details| details.seasons.as_ref())
            .map(|seasons| seasons.iter().map(|season| season.season).collect())
            .unwrap_or_default();
        self.run(async move {
            let lang = words().lang();
            let loaded = self.all_of(numbers).await;
            let whole: Option<Vec<(i32, Vec<Rc<Episode>>)>> = loaded
                .into_iter()
                .map(|(season, episodes)| Some((season, episodes?.to_vec())))
                .collect();
            let grades = match &whole {
                Some(seasons) => self.grades(source, seasons).await,
                None => None,
            };
            let (Some(seasons), Some(grades)) = (whole, grades) else {
                return self.warn(lang.tr("Could not load episode grades"));
            };
            let numbered: Vec<(i32, Vec<i32>)> = seasons
                .iter()
                .map(|(season, episodes)| {
                    (
                        *season,
                        episodes.iter().map(|episode| episode.episode).collect(),
                    )
                })
                .collect();
            let grid = grades_grid(&numbered, &grades);
            if grid.is_empty() {
                return self.warn(lang.tr("No episodes to show yet"));
            }
            let card = GridCard {
                show_title: self.shown_name(),
                kind: Some(lang.tr("TV Show · Episode grades").to_owned()),
                source_label: Some(lang.tr(source.label()).to_owned()),
            };
            share_grid(card, grid, self.pictures());
        });
    }

    /// The grade the reader gave the episode at `spot`, and their own picture of it.
    fn own_of(self, spot: (i32, i32)) -> (Option<i32>, Option<String>) {
        let history = self.history.peek();
        let history = history.came();
        let watch = history.and_then(|history| history.watched.get(&spot));
        let still = history.and_then(|history| history.still(spot));
        (
            watch.and_then(|watch| watch.rating),
            still.map(|still| still.still_url.clone()),
        )
    }

    /// What the card of the episode at `spot` asks the server for: its ratings, and the series' details, which say
    /// whether it goes on and which an episode's page doesn't load.
    async fn about_episode(self, spot: (i32, i32)) -> (Option<Ratings>, Option<Rc<Details>>) {
        let api = consume_context::<Api>();
        let place = self.title_id().map(|of| EpisodeRef {
            of,
            season: spot.0,
            episode: spot.1,
        });
        let ratings = async { heard(api.episode_ratings(place?).await, "an episode's ratings") };
        let details = async {
            if let Some(details) = self.known() {
                return Some(details);
            }
            let details = api.details(self.title_id()?, words().lang()).await;
            heard(details, "the series' details").map(Rc::new)
        };
        join(ratings, details).await
    }

    /// Shares the card of `episode`, which the reader calls `label` ("3×01"). Its backdrop is its still, the reader's
    /// own first; its grade blends Renar's average and the catalog's.
    pub fn share_episode(self, episode: Rc<Episode>, label: String) {
        self.run(async move {
            let lang = words().lang();
            let spot = (episode.season, episode.episode);
            let (ratings, details) = self.about_episode(spot).await;
            let ours = ratings.map_or((None, 0), |ratings| (ratings.average, ratings.count));
            let grade = episode_grade(ours, (episode.vote_average, episode.vote_count));
            let air = episode_air(episode.air_date.as_deref(), today(), lang);
            let day = episode.air_date.as_deref().filter(|day| !day.is_empty());
            let (own, still) = self.own_of(spot);
            let card = TitleCard {
                title: episode.name.clone(),
                air_date: day.map(|day| day_text(day, lang)),
                rating: grade.value,
                rating_source: grade.source,
                kind: Some(format!("{} · {}", lang.tr("TV Show"), lang.tr("Episode"))),
                show_name: Some(self.shown_name()),
                show_status: self.status(details.as_deref()),
                episode_label: Some(label),
                extra_meta: air.iter().map(|(text, _)| text.clone()).collect(),
                episode_status: air.map(|(_, air)| air),
                ..TitleCard::default()
            };
            let paths = Paths {
                poster: self.pictures().poster.or_else(|| {
                    details
                        .as_ref()
                        .and_then(|details| details.poster_url.clone())
                }),
                backdrop: still.or_else(|| episode.still_url.clone()),
            };
            share_title(card, self.about(details.as_deref(), paths), own);
        });
    }
}
