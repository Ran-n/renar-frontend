/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.656749
+ Revised: 	2026/12/29 16:29:20.748672
*/

//! What a title's page and an episode's page know, and how they keep up with the other screens. What the opener knew is
//! there from the start; each request fills in its own part when it answers.

use std::cell::RefCell;
use std::collections::{BTreeMap, BTreeSet};
use std::rc::Rc;

use dioxus::core::{ScopeId, current_scope_id};
use dioxus::prelude::*;
use futures_util::future::join;
use renar_model_api::{
    Adaptation, Credits, Details, Entry, Episode, Kind, RatingsSummary, WatchEvent,
};
use renar_model_i18n::Lang;
use renar_platform_api::{Api, ApiError, TitleRef};
use renar_ui_shared::{
    Change, Dialogs, Nav, Opening, Toasts, Words, spawn_in, unsent, use_changes,
};
use renar_ui_watch::{Here, change, complain, use_here};

use crate::asks::Ask;
use crate::given::use_given;
use crate::history::{History, Spot, Summary};
use crate::stale::Stale;

/// A part of the page that has to be asked for.
#[derive(Debug, Clone, PartialEq)]
pub enum Answer<T> {
    Waiting,
    /// There is no such thing: a title typed by hand, that the catalog doesn't know.
    Nothing,
    Failed,
    Came(T),
}

impl<T> Answer<T> {
    /// What came, if it has.
    pub const fn came(&self) -> Option<&T> {
        match self {
            Self::Came(answer) => Some(answer),
            _ => None,
        }
    }

    /// Reads what the server said. `None` when the session has ended, which leads to signing in.
    pub fn read(answer: Result<T, ApiError>, what: &'static str) -> Option<Self> {
        Some(match answer {
            Ok(answer) => Self::Came(answer),
            Err(error) if error.is_missing() => Self::Nothing,
            Err(ApiError::SessionOver) => return None,
            Err(error) if renar_ui_auth::ended(&error) => return None,
            Err(error) => {
                tracing::warn!(%error, what, "a part of the page couldn't be loaded");
                Self::Failed
            }
        })
    }
}

/// A season's episodes, in order.
pub type EpisodeList = Rc<Vec<Rc<Episode>>>;

/// The seasons of the title opened last, for its episodes' pages to start from.
#[derive(Clone, Default)]
pub struct Recent(Rc<RefCell<Option<Kept>>>);

/// Whose answers the kept seasons are: the title, the language, and whether the account sees leaks, which are in them.
type Of = (i64, Lang, bool);

struct Kept {
    of: Of,
    seasons: BTreeMap<i32, EpisodeList>,
}

impl Recent {
    /// The episodes of a season, if they were here a moment ago.
    pub fn find(&self, of: Of, season: i32) -> Option<EpisodeList> {
        let kept = self.0.borrow();
        let kept = kept.as_ref().filter(|kept| kept.of == of)?;
        kept.seasons.get(&season).cloned()
    }

    /// Keeps a season; those of any other title go.
    pub fn keep(&self, of: Of, season: i32, episodes: EpisodeList) {
        let mut kept = self.0.borrow_mut();
        let before = kept.take().filter(|kept| kept.of == of);
        let mut now = before.unwrap_or_else(|| Kept {
            of,
            seasons: BTreeMap::new(),
        });
        now.seasons.insert(season, episodes);
        *kept = Some(now);
    }
}

/// Something sent once at a time: a second press while it is on its way does nothing.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub enum Job {
    Add,
    Favourite,
    Status,
    Rewatch,
    Season,
    Show,
    Episode(Spot),
    /// Going to the next or the previous episode.
    Step,
    /// Gathering what the share sheet opens with.
    Share,
}

/// What a screen loads when it opens, and again when anything may have changed.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Loads {
    /// All of a title's page.
    Page,
    /// What an episode's page needs.
    Episode,
    /// What the grid of a series' grades needs.
    Whole,
}

/// The page's state, shared with everything on it.
#[derive(Clone, Copy, PartialEq)]
pub struct Page {
    pub opening: Signal<Opening>,
    /// The reader's own entry, when they have one.
    pub entry: Signal<Option<Entry>>,
    /// Whether it is known if the title is in the library.
    pub settled: Signal<bool>,
    /// Why that couldn't be found out.
    pub problem: Signal<Option<ApiError>>,
    pub details: Signal<Answer<Rc<Details>>>,
    pub credits: Signal<Credits>,
    pub links: Signal<Vec<Adaptation>>,
    /// Counts what changed in the library: an answer about `links` on its way meanwhile may be from before it.
    pub(crate) link_edits: CopyValue<u32>,
    pub history: Signal<Answer<History>>,
    /// The watches of a finished film, the newest first; `None` when they aren't shown.
    pub watches: Signal<Option<Vec<WatchEvent>>>,
    pub seasons: Signal<BTreeMap<i32, Answer<EpisodeList>>>,
    /// Which of `seasons` have to be asked for again.
    pub stale: CopyValue<Stale>,
    /// The season whose episodes are shown.
    pub season: Signal<Option<i32>>,
    /// That season stands in for the reader's, which couldn't be found out.
    pub(crate) is_makeshift: CopyValue<bool>,
    /// The one episode an episode's page shows.
    pub only: Signal<Option<Spot>>,
    /// The question or list open on top.
    pub ask: Signal<Option<Ask>>,
    pub here: Here,
    /// What is on its way.
    busy: Signal<BTreeSet<Job>>,
    /// Counts the statuses that couldn't be saved: the picker then goes back to the stored one.
    pub refused: Signal<u32>,
    /// The page's own component, which outlives its rows and dialogs.
    scope: ScopeId,
    /// What the screen began with.
    pub(crate) loads: CopyValue<Loads>,
    /// Counts loads: an older one that answers late is dropped.
    pub(crate) load: Signal<u32>,
}

/// The state of a page opened with `opening`, provided to everything on it and kept up with the other screens.
/// `only` is the one episode an episode's page shows.
pub fn use_page(opening: &Opening, only: Option<Spot>) -> Page {
    let entry = opening.entry.as_deref().cloned();
    let known = entry.is_some();
    let page = Page {
        opening: use_signal(|| opening.clone()),
        entry: use_signal(|| entry),
        settled: use_signal(|| known),
        problem: use_signal(|| None),
        details: use_signal(|| Answer::Waiting),
        credits: use_signal(Credits::default),
        links: use_signal(Vec::new),
        link_edits: use_hook(|| CopyValue::new(0)),
        history: use_signal(|| Answer::Waiting),
        watches: use_signal(|| None),
        seasons: use_signal(BTreeMap::new),
        stale: use_hook(|| CopyValue::new(Stale::default())),
        season: use_signal(|| only.map(|(season, _)| season)),
        is_makeshift: use_hook(|| CopyValue::new(false)),
        only: use_signal(|| only),
        ask: use_signal(|| None),
        here: use_here(),
        busy: use_signal(BTreeSet::new),
        refused: use_signal(|| 0),
        scope: use_hook(current_scope_id),
        loads: use_hook(|| CopyValue::new(Loads::Page)),
        load: use_signal(|| 0),
    };
    use_root_context(Recent::default);
    use_changes(move |change| page.hear(change));
    use_given(&page);
    use_context_provider(|| page)
}

impl Page {
    pub fn kind(self) -> Kind {
        self.opening.peek().kind
    }

    /// The title's id in the catalog. The entry's comes first: it changes when the entry is linked to another title.
    pub fn title_id(self) -> Option<i64> {
        let own = self.entry.peek().as_ref().and_then(|entry| entry.title_id);
        own.or(self.opening.peek().title_id)
    }

    /// The id of the reader's entry.
    pub fn entry_id(self) -> Option<i64> {
        self.entry.peek().as_ref().map(|entry| entry.id)
    }

    /// The name the title was made with, the same in every language: what the server finds it by.
    pub fn name(self) -> String {
        let own = self.entry.peek().as_ref().map(|entry| entry.title.clone());
        own.unwrap_or_else(|| self.opening.peek().name.clone())
    }

    /// The name shown; the caller is redrawn when a better one comes.
    pub fn shown_name(self) -> String {
        let details = self.details.read();
        let named = details
            .came()
            .map(|details| details.title.clone())
            .filter(|name| !name.is_empty());
        named
            .or_else(|| {
                self.entry
                    .read()
                    .as_ref()
                    .map(|entry| entry.display_title.clone())
            })
            .unwrap_or_else(|| self.opening.read().name.clone())
    }

    /// How the server knows the title; the caller is redrawn when it changes.
    pub fn reference(self) -> TitleRef {
        let (entry, opening) = (self.entry.read(), self.opening.read());
        let own = entry.as_ref();
        TitleRef {
            kind: opening.kind,
            id: own.and_then(|entry| entry.title_id).or(opening.title_id),
            name: own.map_or_else(|| opening.name.clone(), |entry| entry.title.clone()),
        }
    }

    /// What another page of this title can start from.
    pub fn as_opening(self) -> Opening {
        Opening {
            title_id: self.title_id(),
            entry: self.entry.peek().clone().map(Box::new),
            ..self.opening.peek().clone()
        }
    }

    /// Opens a question or list on top; not over another screen.
    pub fn open(mut self, ask: Ask) {
        if self.here.is_open() {
            self.ask.set(Some(ask));
        }
    }

    /// Opens a question the reader didn't ask for, unless they have a dialog open by now, the page's or any other: that one
    /// stays, and the question isn't asked.
    pub fn offer(self, ask: Ask) {
        let is_free = self.ask.peek().is_none()
            && !consume_context::<Dialogs>().any(consume_context::<Nav>());
        if is_free {
            self.open(ask);
        }
    }

    /// Closes whatever is open on top.
    pub fn close(mut self) {
        self.ask.set(None);
    }

    /// Runs `work` for as long as the page is there, even when the row or dialog that started it is drawn no more.
    pub fn run(self, work: impl Future<Output = ()> + 'static) {
        spawn_in(self.scope, work);
    }

    /// Runs `work` unless the same `job` is still on its way.
    pub fn once(self, job: Job, work: impl Future<Output = ()> + 'static) {
        // it may read first and write only then: closing the app waits for all of it
        let held = unsent().hold();
        self.once_reading(job, async move {
            let _held = held;
            work.await;
        });
    }

    /// As [`Self::once`], for `work` that saves nothing: closing the app doesn't wait for it.
    pub fn once_reading(mut self, job: Job, work: impl Future<Output = ()> + 'static) {
        if self.busy.peek().contains(&job) {
            return;
        }
        self.busy.write().insert(job);
        self.run(async move {
            work.await;
            self.busy.write().remove(&job);
        });
    }

    /// Whether `job` is on its way; the caller is redrawn when anything starts or ends.
    pub fn is_busy(self, job: Job) -> bool {
        self.busy.read().contains(&job)
    }

    /// Says something was done; not over another screen.
    pub fn say(self, text: impl Into<String>) {
        if self.here.is_open() {
            consume_context::<Toasts>().say(text);
        }
    }

    /// Says what went wrong; not over another screen.
    pub fn warn(self, text: impl Into<String>) {
        if self.here.is_open() {
            consume_context::<Toasts>().complain(text);
        }
    }

    /// Writes to the entry, and says so when that fails.
    pub async fn send<T, F>(self, write: impl FnOnce(Api, i64) -> F) -> Option<T>
    where
        T: 'static,
        F: Future<Output = Result<T, ApiError>> + 'static,
    {
        let entry = self.entry_id()?;
        let done = change(entry, |api| write(api, entry)).await;
        done.inspect_err(|error| complain(error, None)).ok()
    }

    /// Takes over what a write answered: the numbers, and where the entry is now.
    pub fn take(mut self, summary: &RatingsSummary) {
        if let Answer::Came(history) = &mut *self.history.write() {
            history.summary = Summary::from(summary);
        }
        if let Some(entry) = &mut *self.entry.write() {
            entry.move_to(summary.item_status, summary.item_episodes_watched);
            entry.current_season = summary.item_current_season;
            entry.current_episode = summary.item_current_episode;
            entry.rating = summary.overall_rating;
        }
    }

    /// Changes what is known of the reader's watches, once it is known.
    pub fn edit(mut self, edit: impl FnOnce(&mut History)) {
        if let Answer::Came(history) = &mut *self.history.write() {
            edit(history);
        }
    }

    /// Keeps up with a change made here or on another screen.
    fn hear(mut self, change: Change) {
        self.hear_links(&change);
        match change {
            Change::Entry(entry) if self.is_mine(&entry) => {
                if self.entry.peek().as_ref() != Some(&*entry) {
                    self.entry.set(Some(*entry));
                }
                self.settled.set(true);
                if self.problem.peek().is_some() {
                    self.problem.set(None); // what couldn't be found out is known now
                }
                self.run(self.read_again());
            }
            Change::Removed(entry) if self.entry_id() == Some(entry) => {
                self.forget();
                // an answer already on its way would bring it back
                self.load_again();
            }
            Change::Everything => {
                self.outdate_seasons();
                self.load_again();
            }
            Change::Entry(_) | Change::Removed(_) => {}
        }
    }

    /// The title left the library. It keeps its place in the catalog, so it can be added again.
    pub fn forget(mut self) {
        let opening = Opening {
            entry: None,
            ..self.as_opening()
        };
        self.opening.set(opening);
        self.entry.set(None);
        self.history.set(Answer::Waiting);
        self.watches.set(None);
    }

    /// What the reader watched couldn't be read: what is shown stays, and an episode's page says it may be old.
    fn stale(mut self) {
        let unknown = self.history.peek().came().is_none();
        if unknown {
            self.history.set(Answer::Failed);
        }
        if unknown || self.only.peek().is_some() {
            self.warn(words().tr("Could not load what you have watched"));
        }
    }

    fn is_mine(self, entry: &Entry) -> bool {
        match self.entry_id() {
            Some(own) => own == entry.id,
            None => entry.title_id.is_some() && entry.title_id == self.title_id(),
        }
    }

    /// Reads again what the reader has watched, and once more when something is written meanwhile, on any screen. A load
    /// that starts brings it by itself.
    pub async fn read_again(mut self) {
        let Some(entry) = self.entry_id() else { return };
        let load = *self.load.peek();
        let ask = move || async move {
            join(consume_context::<Api>().watched(entry), self.ask_watches()).await
        };
        let Some((watched, film)) = self.newest((entry, load), ask).await else {
            return;
        };
        self.show_watches(film);
        match watched {
            Ok(watched) => {
                let history = Answer::Came(History::from(watched));
                if *self.history.peek() != history {
                    self.history.set(history);
                }
            }
            // another device removed it
            Err(error) if error.is_missing() => return self.load_entry(load).await,
            Err(error) => {
                tracing::warn!(%error, "what was watched couldn't be read again");
                self.stale();
            }
        }
        self.pick_season(); // it waited for this when the title was added before the catalog had answered
    }
}

/// The page the caller is on.
pub fn use_this_page() -> Page {
    use_context::<Page>()
}

/// The texts in use, inside a task or a handler.
pub fn words() -> Words {
    consume_context::<Words>()
}

#[cfg(test)]
mod tests;
