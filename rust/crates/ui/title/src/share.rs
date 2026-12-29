/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:30.798583
+ Revised: 	2026/12/29 16:29:20.925908
*/

//! The pictures a title's page shares: the title's own card, a season's and an episode's. Each says what the page says,
//! and is drawn elsewhere. A series' card brings its grades along (`grades/share.rs`), for whoever picks their grid.

use std::rc::Rc;

use dioxus::prelude::*;
use futures_util::future::join;
use renar_model_api::{Details, Episode, Kind, Ratings};
use renar_model_i18n::Lang;
use renar_platform_api::{Api, ApiError, EpisodeRef};
use renar_ui_home::wording::dates::air_date_text;
use renar_ui_home::wording::facts::episodes_text;
use renar_ui_home::wording::media::kind_label;
use renar_ui_share::wording::{
    episode_air, episode_grade, season_run, show_facts, show_status, title_grade,
};
use renar_ui_share::{
    About, EpisodeAir, GradesOf, Paths, SeasonCard, TitleCard, share_grades, share_season,
    share_series, share_title,
};
use renar_ui_watch::today;

use crate::page::{Job, Page, words};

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

/// What the card of `episode` says of whether it is out, by its official day alone: a picture that is sent around never
/// says that something leaked.
fn air_of(episode: &Episode, lang: Lang) -> Option<(String, EpisodeAir)> {
    episode_air(episode.air_date.as_deref(), today(), lang)
}

impl Page {
    fn known(self) -> Option<Rc<Details>> {
        self.details.peek().came().cloned()
    }

    /// The poster and the backdrop the page shows: the reader's own choice first.
    pub fn pictures(self) -> Paths {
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
            translated: self.shown_name(),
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

    /// Gathers what the share sheet opens with, once at a time, and has `open` open it, unless the reader has gone to
    /// another screen or another episode meanwhile.
    fn gather<T: 'static>(
        self,
        gathering: impl Future<Output = T> + 'static,
        open: impl FnOnce(T) + 'static,
    ) {
        let only = *self.only.peek();
        self.once_reading(Job::Share, async move {
            let gathered = gathering.await;
            if self.here.is_open() && *self.only.peek() == only {
                open(gathered);
            }
        });
    }

    /// Shares the title's card.
    pub fn share(self) {
        self.gather(self.card(), move |(card, about, own)| match self.grades() {
            Some(grades) => share_series((card, own), about, grades),
            None => share_title(card, about, own),
        });
    }

    /// Opens the sheet on the grid of the series' grades, with those of the source kept under `whose`.
    pub fn share_grades(self, whose: &'static str) {
        self.gather(self.card(), move |(card, about, own)| {
            if let Some(grades) = self.grades() {
                share_grades((card, own), about, grades.starting_with(whose));
            }
        });
    }

    fn grades(self) -> Option<GradesOf> {
        let is_series = self.kind() == Kind::TvShow;
        is_series.then(|| self.grades_to_share()).flatten()
    }

    /// The title's card, and the reader's own grade. The card's is the average of Renar's readers or else the
    /// catalog's, asked for now.
    async fn card(self) -> (TitleCard, About, Option<i32>) {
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
        (card, self.about(details, self.pictures()), own)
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
        self.gather(self.all_of([season]), move |loaded| {
            let lang = words().lang();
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
        let spot = (episode.season, episode.episode);
        self.gather(self.about_episode(spot), move |(ratings, details)| {
            let lang = words().lang();
            let ours = ratings.map_or((None, 0), |ratings| (ratings.average, ratings.count));
            let grade = episode_grade(ours, (episode.vote_average, episode.vote_count));
            let air = air_of(&episode, lang);
            let day = episode.air_date.as_deref().filter(|day| !day.is_empty());
            let (own, still) = self.own_of(spot);
            let card = TitleCard {
                title: episode.name.clone(),
                air_date: day.map(|day| air_date_text(day, lang)),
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

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_model_api::{Episode, Kind};
    use renar_model_i18n::Lang;
    use renar_platform_settings::Settings;
    use renar_ui_share::{ShareSheet, use_sharer};
    use renar_ui_shared::testing::{settle, use_app};
    use renar_ui_shared::{Dialogs, Nav, Opening, Screen};

    use super::air_of;
    use crate::page::{Job, Page, use_page};

    #[component]
    fn App() -> Element {
        use_app();
        use_context_provider(Settings::default);
        use_sharer();
        let film = Opening {
            kind: Kind::Film,
            title_id: Some(1),
            name: "Winter Meridian".into(),
            poster: None,
            entry: None,
            isbn: None,
        };
        let page = use_page(&film, None);
        use_context_provider(|| page);
        rsx! {
            ShareSheet {}
        }
    }

    /// Presses Share twice and does `then`. Whether the sheet opened.
    fn opens_after(then: impl FnOnce()) -> bool {
        let mut dom = VirtualDom::new(App);
        dom.rebuild_in_place();
        settle(&mut dom);
        let page = dom.in_scope(ScopeId::APP, consume_context::<Page>);
        let is_busy = |dom: &VirtualDom| dom.in_scope(ScopeId::APP, || page.is_busy(Job::Share));
        dom.in_scope(ScopeId::APP, || {
            page.share();
            page.share();
            then();
        });
        assert!(is_busy(&dom), "it shows that it is on its way");
        settle(&mut dom);
        assert!(!is_busy(&dom));
        dom.in_scope(ScopeId::APP, || {
            consume_context::<Dialogs>().close_newest(consume_context::<Nav>())
        })
    }

    #[test]
    fn the_card_of_a_leaked_episode_says_that_it_hasn_t_aired() {
        let episode = Episode {
            air_date: Some("9000-01-02".to_owned()),
            leaked_at: Some(jiff::Timestamp::UNIX_EPOCH),
            ..Episode::default()
        };
        let said = air_of(&episode, Lang::English).map(|(text, _)| text);
        assert_eq!(said.as_deref(), Some("Unaired"));
    }

    #[test]
    fn the_sheet_opens_only_over_the_screen_it_was_asked_from() {
        assert!(opens_after(|| {}));
        assert!(!opens_after(|| consume_context::<Nav>().go(Screen::About)));
        let next = || consume_context::<Page>().only.set(Some((1, 2)));
        assert!(!opens_after(next), "they slid on to the next episode");
    }
}
