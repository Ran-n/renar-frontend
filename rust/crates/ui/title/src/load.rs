/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.586021
+ Revised: 	2026/12/28 04:18:26.656503
*/

//! Asking for everything on a page at once.

use std::rc::Rc;

use dioxus::prelude::*;
use futures_util::StreamExt;
use futures_util::future::{join, join3, join5};
use renar_model_api::{Entry, Kind, Status};
use renar_platform_api::{Api, ApiError, Part};

use crate::history::History;
use crate::page::{Answer, EpisodeList, Loads, Page, Recent, words};
use crate::seasons::default_season;

/// Seasons asked for at a time: a long show has dozens.
pub const AT_ONCE: usize = 4;

impl Page {
    /// Loads again what the screen began with.
    pub fn load_again(self) {
        let loads = *self.loads.peek();
        match loads {
            Loads::Page => self.load(),
            Loads::Episode => self.load_episode(),
            Loads::Whole => self.load_whole(),
        }
    }

    /// Notes that the screen `loads` now. The number of this load.
    fn start(mut self, loads: Loads) -> u32 {
        self.loads.set(loads);
        self.problem.set(None);
        self.load += 1;
        *self.load.peek()
    }

    /// Loads the page, or loads it again: what is on screen stays until the new answers are there.
    pub fn load(self) {
        let load = self.start(Loads::Page);
        self.run(async move {
            Box::pin(join5(
                self.load_entry(load),
                self.load_details(load),
                self.load_credits(load),
                self.load_links(load),
                self.load_season(self.guess()),
            ))
            .await;
        });
    }

    /// Loads what an episode's page needs: its season, the entry, and what the reader watched.
    pub fn load_episode(self) {
        let load = self.start(Loads::Episode);
        let season = self.guess();
        self.run(async move {
            Box::pin(join(self.load_entry(load), self.load_season(season))).await;
        });
    }

    /// Loads what the grid of a series' grades needs of the page: every season, the entry, and what the reader watched.
    pub fn load_whole(self) {
        let load = self.start(Loads::Whole);
        self.run(async move {
            let seasons = async {
                self.load_details(load).await;
                self.load_seasons().await;
            };
            Box::pin(join(self.load_entry(load), seasons)).await;
        });
    }

    /// Asks for the episodes of every season that isn't here or on its way.
    async fn load_seasons(self) {
        let seasons: Vec<i32> = {
            let details = self.details.peek();
            let seasons = details.came().and_then(|details| details.seasons.as_ref());
            let seasons = seasons.into_iter().flatten();
            seasons.map(|season| season.season).collect()
        };
        let loading = seasons.into_iter().map(|season| self.load_season(season));
        let loading = futures_util::stream::iter(loading).buffer_unordered(AT_ONCE);
        loading.collect::<()>().await;
    }

    /// The season most likely to be shown, asked for before the page knows for sure.
    fn guess(self) -> i32 {
        let entry = self.entry.peek();
        let of_entry = entry
            .as_ref()
            .and_then(|entry| entry.next_season.or(entry.current_season));
        (*self.season.peek()).or(of_entry).unwrap_or(1)
    }

    fn is_old(self, load: u32) -> bool {
        *self.load.peek() != load
    }

    /// Finds the reader's entry. One that another device removed may be there again as a new one, or not at all.
    async fn load_entry(self, load: u32) {
        let api = consume_context::<Api>();
        if let Some(entry) = self.entry_id() {
            let reading = join3(api.entry(entry), api.watched(entry), self.load_watches());
            let (answer, watched, ()) = reading.await;
            if self.is_old(load) {
                return;
            }
            let is_gone = matches!(&answer, Err(error) if error.is_missing());
            if !is_gone {
                self.show_history(watched.map(History::from));
                self.show_answer(answer.map(Some), Some(entry)).await;
                return;
            }
            self.forget();
        }
        let found = match self.title_id() {
            Some(title) => api.entry_of(title).await,
            None => Ok(None),
        };
        if !self.is_old(load) {
            self.show_answer(found, None).await;
        }
    }

    /// Shows the entry the server has, or that there is none. `before` is the one that was asked for.
    pub async fn show_answer(
        mut self,
        found: Result<Option<Entry>, ApiError>,
        before: Option<i64>,
    ) {
        match found {
            Ok(entry) => self.show_entry(entry, before).await,
            Err(ApiError::SessionOver) => {}
            Err(error) if renar_ui_auth::ended(&error) => {}
            // what the reader did with the title stays in their hands, with what is known of it
            Err(error) if *self.settled.peek() => {
                tracing::warn!(%error, "the reader's entry couldn't be read again");
                self.warn(words().error(&error));
            }
            Err(error) => self.problem.set(Some(error)),
        }
    }

    async fn show_entry(mut self, entry: Option<Entry>, before: Option<i64>) {
        // the question was on its way when the reader added it
        if entry.is_none() && self.entry_id().is_some() {
            return;
        }
        let found = entry.as_ref().map(|entry| entry.id);
        if *self.entry.peek() != entry {
            self.entry.set(entry);
        }
        self.settled.set(true);
        if let Some(entry) = found.filter(|_| before.is_none()) {
            let api = consume_context::<Api>();
            let (watched, ()) = join(api.watched(entry), self.load_watches()).await;
            self.show_history(watched.map(History::from));
        } else if self.watches.peek().is_none() {
            self.load_watches().await; // the opener didn't know that the film is finished
        }
        self.pick_season();
    }

    fn show_history(mut self, history: Result<History, ApiError>) {
        let Some(history) = Answer::read(history, "what the reader watched") else {
            return;
        };
        let failed = !matches!(history, Answer::Came(_));
        // a history already on screen is better than none
        if failed && self.history.peek().came().is_some() {
            return;
        }
        if failed && self.kind() == Kind::TvShow && self.only.peek().is_none() {
            self.warn(words().tr("Could not load what you have watched"));
        }
        self.history
            .set(if failed { Answer::Failed } else { history });
        self.pick_season();
    }

    async fn load_details(mut self, load: u32) {
        let Some(title) = self.title_id() else {
            self.details.set(Answer::Nothing);
            return;
        };
        let answer = consume_context::<Api>()
            .details(title, words().lang())
            .await;
        let Some(answer) = Answer::read(answer.map(Rc::new), "the catalog's details") else {
            return;
        };
        let kept = answer == Answer::Failed && self.details.peek().came().is_some();
        if !kept && !self.is_old(load) && *self.details.peek() != answer {
            self.details.set(answer);
            self.pick_season();
        }
    }

    async fn load_credits(mut self, load: u32) {
        let Some(title) = self.title_id() else { return };
        let answer = consume_context::<Api>().credits(title).await;
        if let Some(Answer::Came(credits)) = Answer::read(answer, "the cast")
            && !self.is_old(load)
            && *self.credits.peek() != credits
        {
            self.credits.set(credits);
        }
    }

    /// The books a film or series comes from. The row is an extra: without an answer it is simply not there.
    async fn load_links(mut self, load: u32) {
        let Some(title) = self.title_id() else { return };
        let answer = consume_context::<Api>().adaptations(title).await;
        if let Some(Answer::Came(mut links)) = Answer::read(answer, "the linked titles") {
            links.sort_by(|a, b| {
                (a.year.unwrap_or(0), &a.title).cmp(&(b.year.unwrap_or(0), &b.title))
            });
            let new = !self.is_old(load) && *self.links.peek() != links;
            if new {
                self.links.set(links);
            }
        }
    }

    /// The watches of a finished film, for its date and place.
    pub async fn load_watches(mut self) {
        let finished = {
            let entry = self.entry.peek();
            let finished = entry
                .as_ref()
                .filter(|entry| entry.status == Status::Completed);
            finished
                .filter(|entry| entry.media_type == Kind::Film)
                .map(|entry| entry.id)
        };
        let watches = match finished {
            None => None,
            Some(entry) => {
                let answer = consume_context::<Api>()
                    .watch_events(entry, Part::Whole)
                    .await;
                match Answer::read(answer, "the film's watches") {
                    Some(Answer::Came(watches)) => Some(watches),
                    _ => return,
                }
            }
        };
        if *self.watches.peek() != watches {
            self.watches.set(watches);
        }
    }

    /// Opens the season the reader is at, once both the seasons and what they watched are known. A season they chose
    /// stays.
    pub fn pick_season(mut self) {
        if self.season.peek().is_some() || !*self.settled.peek() {
            return;
        }
        let waiting = self.entry_id().is_some() && *self.history.peek() == Answer::Waiting;
        let season = {
            let details = self.details.peek();
            let seasons = details
                .came()
                .and_then(|details| details.seasons.as_deref());
            let history = self.history.peek();
            default_season(seasons.unwrap_or_default(), history.came())
        };
        if let Some(season) = season.filter(|_| !waiting) {
            self.season.set(Some(season));
            self.run(self.load_season(season));
        }
    }

    /// Shows `season`, from its first page when it was seen before.
    pub fn open_season(mut self, season: i32) {
        self.season.set(Some(season));
        self.run(self.load_season(season));
        if *self.history.peek() == Answer::Failed {
            self.run(self.read_again());
        }
    }

    /// The seasons that are here may have new episodes, or other names in another language: each is asked for again when
    /// it is next wanted, and stays on screen until then.
    pub fn outdate_seasons(mut self) {
        let seasons = self.seasons.peek();
        let here = seasons
            .iter()
            .filter(|(_, answer)| **answer != Answer::Failed);
        self.stale.write().mark(here.map(|(season, _)| *season));
    }

    /// Asks for the episodes of `season`, unless they are here or on their way. One that failed, or is out of date, is asked
    /// for again.
    pub async fn load_season(mut self, season: i32) {
        let known = matches!(
            self.seasons.peek().get(&season),
            Some(Answer::Waiting | Answer::Came(_))
        );
        let known = known && !self.stale.write().renew(season);
        if known || self.kind() != Kind::TvShow || self.title_id().is_none() {
            return;
        }
        if self.episodes_of(season).is_none() {
            let recent = self.title_id().and_then(|title| {
                consume_context::<Recent>().find((title, words().lang()), season)
            });
            let first = recent.map_or(Answer::Waiting, Answer::Came);
            self.seasons.write().insert(season, first);
        }
        self.fetch_season(season).await;
    }

    pub async fn fetch_season(mut self, season: i32) {
        let Some(title) = self.title_id() else { return };
        let lang = words().lang();
        let number = self.stale.write().ask();
        let answer = consume_context::<Api>().season(title, season, lang).await;
        let answer =
            answer.map(|episodes| Rc::new(episodes.into_iter().map(Rc::new).collect::<Vec<_>>()));
        let Some(answer) = Answer::read(answer, "a season's episodes") else {
            return;
        };
        if self.stale.peek().is_old(season, number) {
            return;
        }
        if let Answer::Came(episodes) = &answer {
            self.stale.write().take(season, number);
            consume_context::<Recent>().keep((title, lang), season, episodes.clone());
        }
        let stays = answer == Answer::Failed && self.episodes_of(season).is_some();
        if stays {
            self.stale.write().mark([season]); // the next time asks again
        }
        let new = !stays && self.seasons.peek().get(&season) != Some(&answer);
        if new {
            self.seasons.write().insert(season, answer);
        }
    }

    /// The episodes of `season` that are here already.
    pub fn episodes_of(self, season: i32) -> Option<EpisodeList> {
        self.seasons
            .peek()
            .get(&season)
            .and_then(Answer::came)
            .cloned()
    }

    /// Each of `seasons` with its episodes, or without when they couldn't be loaded.
    pub async fn all_of(
        mut self,
        seasons: impl IntoIterator<Item = i32>,
    ) -> Vec<(i32, Option<EpisodeList>)> {
        let loading = seasons.into_iter().map(|season| async move {
            if self.stale.write().renew(season) || self.episodes_of(season).is_none() {
                self.fetch_season(season).await;
            }
            (season, self.episodes_of(season))
        });
        futures_util::stream::iter(loading)
            .buffered(AT_ONCE)
            .collect()
            .await
    }
}
