/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:48.786035
+ Revised: 	2026/12/25 02:50:48.786035
*/

//! What the library screen has loaded. It lives above the screen.

use dioxus::core::{Runtime, ScopeId, current_scope_id};
use dioxus::prelude::*;
use renar_model_api::User;
use renar_model_i18n::Lang;
use renar_platform_api::{Api, ApiError, LibraryFilter, Page};
use renar_platform_settings::Settings;
use renar_ui_lists::{Tail, is_over};
use renar_ui_shared::{Account, Nav, Screen, Toasts, Words};

use crate::ask::Ask;
use crate::kept;
use crate::rows::{Row, add};

/// Filters whose first page is remembered, to show at once when the reader returns to one.
const REMEMBERED: usize = 16;

/// What is asked over the shelf.
#[derive(Debug, Clone, PartialEq)]
pub enum Asking {
    /// What to do with a title.
    Menu(Row),
    /// Whether to remove it.
    Remove(Row),
    /// Which list it goes on.
    List(Row),
}

/// The library's state, shared through the context.
#[derive(Clone, Copy, PartialEq)]
pub struct Library {
    /// What is asked for.
    pub filter: Signal<LibraryFilter>,
    /// Unread notifications.
    pub unread: Signal<i32>,
    /// The rows loaded; `None` while the first page is on its way.
    pub(crate) rows: Signal<Option<Vec<Row>>>,
    /// Why the first page didn't come.
    pub(crate) problem: Signal<Option<ApiError>>,
    /// What follows the last row.
    pub(crate) tail: Signal<Tail>,
    /// Counts the shelves begun: each starts at its top.
    pub(crate) shelf: Signal<u32>,
    /// The question that is open.
    pub(crate) asking: Signal<Option<Asking>>,
    /// The search box's text.
    pub(crate) typed: Signal<String>,
    /// Counts the times the search box was emptied from outside it.
    pub(crate) round: Signal<u32>,
    /// Counts the changes of the search box, to search once the reader stops typing.
    pub(crate) turn: CopyValue<u32>,
    /// The series whose next episode is being marked.
    pub(crate) marking: CopyValue<Vec<i64>>,
    /// The first page of the filters seen last.
    pub(crate) seen: CopyValue<Vec<(LibraryFilter, Vec<Row>)>>,
    /// Counts loads: an older one that answers late is dropped.
    pub(crate) load: CopyValue<u64>,
    /// The newest load hasn't answered.
    pub(crate) loading: CopyValue<bool>,
    /// The reader reached the end while a load was on its way: the next page follows it.
    at_the_end: CopyValue<bool>,
    /// Whose filters these are.
    owner: CopyValue<Option<i64>>,
    /// The language the titles were asked for in.
    lang: CopyValue<Lang>,
    /// Where it lives: what it sends goes on when a menu or the screen closes.
    scope: ScopeId,
}

impl Library {
    /// An empty library; call where its signals should live, under the app's own context.
    #[must_use]
    pub fn new() -> Self {
        Self {
            filter: Signal::default(),
            unread: Signal::new(0),
            rows: Signal::new(None),
            problem: Signal::new(None),
            tail: Signal::new(Tail::End),
            shelf: Signal::new(0),
            asking: Signal::new(None),
            typed: Signal::new(String::new()),
            round: Signal::new(0),
            turn: CopyValue::new(0),
            marking: CopyValue::new(Vec::new()),
            seen: CopyValue::new(Vec::new()),
            load: CopyValue::new(0),
            loading: CopyValue::new(false),
            at_the_end: CopyValue::new(false),
            owner: CopyValue::new(None),
            lang: CopyValue::new(Lang::default()),
            scope: current_scope_id(),
        }
    }

    /// Runs `work` for as long as the library lives, with the app's context at hand.
    pub(crate) fn go(self, work: impl Future<Output = ()> + 'static) {
        Runtime::current().in_scope(self.scope, || {
            spawn(work);
        });
    }

    /// The screen was built, once a session: nothing of an earlier account's is left on it.
    pub fn open(mut self) {
        self.unread.set(0);
        self.asking.set(None);
        self.marking.set(Vec::new());
        self.seen.set(Vec::new());
        self.empty_the_box();
        self.lang.set(consume_context::<Words>().lang());
        let user = consume_context::<Account>().now().map(|user| user.id);
        self.owner.set(user);
        self.filter
            .set(kept::filters(&consume_context::<Settings>(), user));
        self.start();
        self.count_unread();
    }

    /// Follows the account and the language: the filters are the account's own, and titles are named in its language.
    pub fn follow(mut self, user: Option<&User>, lang: Lang) {
        let user = user.map(|user| user.id);
        let is_other = user.is_some() && user != self.owner.cloned();
        let speaks_other = lang != self.lang.cloned();
        if !is_other && !speaks_other {
            return;
        }
        self.lang.set(lang);
        self.seen.set(Vec::new());
        if is_other {
            self.owner.set(user);
            let left = kept::filters(&consume_context::<Settings>(), user);
            if left != *self.filter.peek() {
                self.filter.set(left);
                self.start();
                return;
            }
        }
        if speaks_other {
            self.load();
        }
    }

    /// Changes what is asked for and shows it. The filters are kept for the next time.
    pub fn change(mut self, edit: impl FnOnce(&mut LibraryFilter)) {
        let mut wanted = self.filter.peek().clone();
        edit(&mut wanted);
        if wanted == *self.filter.peek() {
            self.load();
            return;
        }
        let settings = consume_context::<Settings>();
        kept::save_filters(&settings, self.owner.cloned(), &wanted);
        self.filter.set(wanted);
        self.start();
    }

    /// Begins a shelf: with the page last seen under this filter, if any, while the newest is on its way.
    fn start(mut self) {
        let seen = self.seen.peek().iter().find_map(|(known, rows)| {
            let is_this = *known == *self.filter.peek();
            is_this.then(|| rows.clone())
        });
        self.rows.set(seen);
        self.at_the_end.set(false);
        self.tail.set(Tail::Loading);
        *self.shelf.write() += 1;
        self.load();
    }

    /// Loads again every page that is open, and the unread count. What is on screen stays until all of it is there, so
    /// nobody loses their place.
    pub fn refresh(self) {
        self.load();
        self.count_unread();
    }

    /// Asks how many notifications are unread.
    pub fn count_unread(mut self) {
        self.go(async move {
            match consume_context::<Api>().unread().await {
                Ok(unread) => self.unread.set(unread),
                Err(error) => tracing::warn!(%error, "could not count the unread notifications"),
            }
        });
    }

    pub(crate) fn load(mut self) {
        let load = self.load.cloned() + 1;
        self.load.set(load);
        self.loading.set(true);
        if self.problem.peek().is_some() {
            self.problem.set(None);
        }
        self.go(async move {
            let ask = self.ask();
            let open = self.rows.peek().as_ref().map_or(0, Vec::len);
            let page = ask.pages(open).await;
            if self.load.cloned() != load {
                return;
            }
            self.loading.set(false);
            match page {
                Ok(page) => self.show(page, ask),
                Err(error) => self.failed(error),
            }
        });
    }

    fn ask(self) -> Ask {
        let account = consume_context::<Account>().now();
        Ask {
            api: consume_context::<Api>(),
            filter: self.filter.peek().clone(),
            lang: self.lang.cloned(),
            size: kept::page_size(&consume_context::<Settings>(), account.as_ref()),
        }
    }

    fn show(mut self, page: Page<Row>, ask: Ask) {
        self.tail.set(Tail::after(page.more));
        let first = page.rows.iter().take(ask.size).cloned().collect();
        let mut seen = self.seen.write();
        seen.retain(|(known, _)| *known != ask.filter);
        if seen.len() == REMEMBERED {
            seen.remove(0);
        }
        seen.push((ask.filter, first));
        drop(seen);
        if self.rows.peek().as_ref() != Some(&page.rows) {
            self.rows.set(Some(page.rows));
        }
        if self.at_the_end.replace(false) {
            self.load_more();
        }
    }

    /// With titles on screen a line at the foot is enough, and only for a reader who still looks at them.
    fn failed(mut self, error: ApiError) {
        if is_over(&error) {
            return;
        }
        if self.rows.peek().is_none() {
            self.problem.set(Some(error));
            return;
        }
        if *self.tail.peek() == Tail::Loading {
            self.tail.set(Tail::Failed);
        }
        let layers = consume_context::<Nav>().layers();
        if layers
            .iter()
            .any(|layer| layer.open && layer.screen == Screen::Library)
        {
            let words = consume_context::<Words>();
            consume_context::<Toasts>().complain(words.error(&error));
        }
    }

    /// Loads the next page, if there is one to ask for.
    pub(crate) fn load_more(mut self) {
        if self.loading.cloned() {
            self.at_the_end.set(true);
            return;
        }
        if !self.tail.peek().can_load() {
            return;
        }
        self.tail.set(Tail::Loading);
        let load = self.load.cloned();
        self.go(async move {
            let ask = self.ask();
            let from = self.rows.peek().as_ref().map_or(0, Vec::len);
            let page = ask.page(from, ask.size).await;
            if self.load.cloned() != load {
                return;
            }
            match page {
                Ok(page) => {
                    self.tail.set(Tail::after(page.more));
                    add(self.rows.write().get_or_insert_default(), page.rows);
                }
                Err(error) if is_over(&error) => {}
                Err(error) => {
                    tracing::warn!(%error, "the next page didn't load");
                    self.tail.set(Tail::Failed);
                }
            }
        });
    }
}

impl Default for Library {
    fn default() -> Self {
        Self::new()
    }
}
