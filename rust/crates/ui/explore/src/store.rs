/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:29.021415
+ Revised: 	2026/12/27 02:03:27.736579
*/

//! What Explore shows and how it gets it. It lives as long as the screen, which stays built until the reader signs out.

use std::collections::BTreeMap;
use std::time::Duration;

use dioxus::core::{Runtime, ScopeId, current_scope_id};
use dioxus::prelude::*;
use renar_model_api::{Found, Kind, Ratings};
use renar_platform_api::ApiError;
use renar_platform_settings::Settings;
use renar_ui_shared::{Account, Change, Nav, Screen, use_changes};

use crate::ask::{Ask, Feed, Filters};
use crate::handed::Handed;
use crate::owned::Owned;
use crate::typed::Typed;

/// How long the reader stops typing before it searches.
const PAUSE: Duration = Duration::from_millis(400);

/// A title on its way out of the library.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Leaving {
    /// Its entry.
    pub entry: i64,
    /// Its name.
    pub name: String,
    /// Whether something the reader put in may go with it.
    pub loses_marks: bool,
}

/// The state of the screen, shared with its parts through the context.
#[derive(Clone, Copy, PartialEq)]
pub struct Explore {
    /// The tab and the feed.
    pub filters: Signal<Filters>,
    /// The search box.
    pub typed: Typed,
    /// The titles; None while they are on their way.
    pub rows: Signal<Option<Vec<Found>>>,
    /// Whether the titles on screen still lack the books.
    pub awaits_books: Signal<bool>,
    /// Why there are none to show.
    pub problem: Signal<Option<ApiError>>,
    /// What Renar's readers give the titles asked about so far.
    pub grades: Signal<BTreeMap<i64, Ratings>>,
    /// What is in the reader's library.
    pub owned: Owned,
    /// The title that is asked about before it is removed.
    pub removing: Signal<Option<Leaving>>,
    pub(crate) kept: CopyValue<Vec<(Ask, Vec<Found>)>>,
    /// Whose filters these are, once it is known.
    reader: CopyValue<Option<i64>>,
    /// The reader picked a tab or a feed: what was saved doesn't replace it.
    picked: CopyValue<bool>,
    /// Changes when the search box's text is to be looked for.
    pub(crate) searches: Signal<u64>,
    /// Counts the keys, so only the last one searches.
    keys: CopyValue<u64>,
    /// Counts the loads: an older one that answers late is dropped.
    pub(crate) load: CopyValue<u64>,
    pub(crate) is_open: Memo<bool>,
    scope: ScopeId,
}

/// The screen's state, loading by itself: when the screen opens, and when anything it asks by changes.
pub fn use_explore() -> Explore {
    let nav = use_context::<Nav>();
    let account = use_context::<Account>();
    let handed = use_context::<Handed>();
    let is_open = use_memo(move || {
        let layers = nav.layers();
        layers
            .iter()
            .any(|layer| layer.open && layer.screen == Screen::Explore)
    });
    let explore = use_context_provider(|| Explore::new(is_open));
    // these two come before the load, so the first one already asks for the right titles
    use_effect(move || {
        if let Some(user) = account.user() {
            explore.belongs_to(user.id);
        }
    });
    use_effect(move || {
        let search = handed.0.read().clone();
        if let Some((kind, text)) = search {
            explore.take_over(handed, kind, &text);
        }
    });
    use_effect(move || {
        let ask = explore.ask();
        if is_open() {
            explore.load(ask);
        }
    });
    use_changes(move |change| explore.heard(&change));
    explore
}

impl Explore {
    fn new(is_open: Memo<bool>) -> Self {
        Self {
            filters: Signal::new(Filters::default()),
            typed: Typed::new(),
            rows: Signal::new(None),
            awaits_books: Signal::new(false),
            problem: Signal::new(None),
            grades: Signal::new(BTreeMap::new()),
            owned: Owned::new(),
            removing: Signal::new(None),
            kept: CopyValue::new(Vec::new()),
            reader: CopyValue::new(None),
            picked: CopyValue::new(false),
            searches: Signal::new(0),
            keys: CopyValue::new(0),
            load: CopyValue::new(0),
            is_open,
            scope: current_scope_id(),
        }
    }

    /// Whether only books are shown; the caller is redrawn when it changes.
    pub fn shows_books(self) -> bool {
        self.filters.read().kind == Some(Kind::Book)
    }

    /// Runs `work` for as long as the screen is built, whichever part of it asked.
    pub fn run(self, work: impl Future<Output = ()> + 'static) {
        Runtime::current().spawn(self.scope, work);
    }

    fn belongs_to(mut self, reader: i64) {
        if *self.reader.peek() == Some(reader) {
            return;
        }
        self.reader.set(Some(reader));
        let settings = consume_context::<Settings>();
        if *self.picked.peek() {
            self.filters.peek().save(&settings, reader);
            return;
        }
        let saved = Filters::saved(&settings, reader);
        if *self.filters.peek() != saved {
            self.filters.set(saved);
        }
    }

    /// Another screen's search wins over the filters the reader left here.
    fn take_over(mut self, mut handed: Handed, kind: Option<Kind>, text: &str) {
        handed.0.set(None);
        self.picked.set(true);
        self.filters.set(Filters {
            kind,
            feed: Feed::Trending,
        });
        self.typed.write(text);
        self.search();
    }

    /// Changes the tab or the feed, and remembers it.
    pub fn pick(mut self, filters: Filters) {
        if *self.filters.peek() == filters {
            return;
        }
        self.picked.set(true);
        self.filters.set(filters);
        if let Some(reader) = *self.reader.peek() {
            filters.save(&consume_context::<Settings>(), reader);
        }
    }

    /// Looks for what is typed once the reader pauses.
    pub fn edited(mut self) {
        let key = *self.keys.peek() + 1;
        self.keys.set(key);
        self.run(async move {
            tokio::time::sleep(PAUSE).await;
            // opening the screen again searches by itself
            if *self.keys.peek() == key && *self.is_open.peek() {
                self.search();
            }
        });
    }

    /// Looks for what is typed now.
    pub fn search(mut self) {
        *self.keys.write() += 1; // a pause still running has nothing left to do
        *self.searches.write() += 1;
    }

    /// Empties the search box.
    pub fn clear(self) {
        self.typed.write("");
        self.typed.focus();
        self.search();
    }

    fn heard(self, change: &Change) {
        self.owned.heard(change);
        if *change == Change::Everything && *self.is_open.peek() {
            self.retry();
        }
    }
}
