/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:48.786035
+ Revised: 	2026/12/28 09:28:27.136446
*/

//! What the library screen has loaded. It lives above the screen.

use dioxus::core::{ScopeId, Task, current_scope_id};
use dioxus::prelude::*;
use renar_model_api::User;
use renar_model_i18n::Lang;
use renar_platform_api::{Api, ApiError, LibraryFilter, Page};
use renar_platform_settings::Settings;
use renar_ui_lists::{Tail, is_over};
use renar_ui_shared::{Account, Nav, Screen, Toasts, Words, rows_seen, rows_wanted, spawn_in};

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
    /// The newest load or next page, which the one after it ends.
    task: CopyValue<Option<Task>>,
    /// Something changed while another screen was open: it is loaded when the reader returns.
    stale: CopyValue<bool>,
    /// How many rows the reader has come to.
    sight: CopyValue<usize>,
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
            task: CopyValue::new(None),
            stale: CopyValue::new(false),
            sight: CopyValue::new(0),
            at_the_end: CopyValue::new(false),
            owner: CopyValue::new(None),
            lang: CopyValue::new(Lang::default()),
            scope: current_scope_id(),
        }
    }

    /// Runs `work` for as long as the library lives, with the app's context at hand.
    pub(crate) fn go(self, work: impl Future<Output = ()> + 'static) {
        spawn_in(self.scope, work);
    }

    /// Runs `work` in the place of the last load, whose answer nobody needs any more.
    fn go_instead(mut self, work: impl Future<Output = ()> + 'static) {
        if let Some(overtaken) = self.task.take() {
            overtaken.cancel();
        }
        let task = spawn_in(self.scope, work);
        self.task.set(Some(task));
    }

    /// The reader scrolled the shelf.
    pub(crate) fn saw(mut self, scrolled: &Event<ScrollData>) {
        let rows = self.rows.peek().as_ref().map_or(0, Vec::len);
        self.sight.set(rows_seen(rows, scrolled));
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
            self.load_when_open();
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
        self.sight.set(0);
        *self.shelf.write() += 1;
        self.load();
        self.at_the_end.set(false); // what was asked for belonged to the shelf before
        self.tail.set(Tail::Loading);
    }

    /// Loads again what the reader has come to, and the unread count. What is on screen stays until all of it is there,
    /// so nobody loses their place.
    pub fn refresh(self) {
        self.load();
        self.count_unread();
    }

    /// The reader is back on the shelf.
    pub(crate) fn returned(self) {
        if self.stale.cloned() {
            self.load();
        }
        self.count_unread();
    }

    /// Loads again if the reader sees it, else once they return: thousands of titles are many requests, and a change
    /// somewhere else may be one of a hundred.
    pub(crate) fn load_when_open(mut self) {
        if consume_context::<Nav>().is_open(&Screen::Library) {
            self.load();
        } else {
            self.stale.set(true);
        }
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
        let takes_a_page_s_place = !self.loading.cloned() && *self.tail.peek() == Tail::Loading;
        if takes_a_page_s_place && self.rows.peek().is_some() {
            self.at_the_end.set(true);
        }
        self.loading.set(true);
        self.stale.set(false);
        if self.problem.peek().is_some() {
            self.problem.set(None);
        }
        self.go_instead(async move {
            let ask = self.ask();
            let loaded = self.rows.peek().as_ref().map_or(0, Vec::len);
            let wanted = rows_wanted(loaded, self.sight.cloned(), ask.size);
            let page = ask.pages(wanted).await;
            if self.load.cloned() != load {
                return;
            }
            self.loading.set(false);
            self.task.set(None); // the next page may follow from here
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
            most: kept::most(account.as_ref()),
        }
    }

    fn show(mut self, page: Page<Row>, ask: Ask) {
        self.tail.set(Tail::after(&page));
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
        if consume_context::<Nav>().is_open(&Screen::Library) {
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
        self.go_instead(async move {
            let ask = self.ask();
            let from = self.rows.peek().as_ref().map_or(0, Vec::len);
            let page = ask.page(from, ask.size).await;
            if self.load.cloned() != load {
                return;
            }
            match page {
                Ok(page) => {
                    self.tail.set(Tail::after(&page));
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

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_platform_settings::Settings;
    use renar_ui_shared::testing::{settle, use_app};
    use renar_ui_shared::{Change, Nav, Screen};

    use super::{Library, Tail};

    /// How often the shelf was asked for.
    fn loads(dom: &VirtualDom) -> u64 {
        dom.in_scope(ScopeId::APP, || consume_context::<Library>().load.cloned())
    }

    /// The next page was dropped for the load, and the reader at the end had to scroll away and back.
    #[test]
    fn a_page_on_its_way_follows_the_load_that_takes_its_place() {
        fn app() -> Element {
            use_app();
            use_context_provider(Settings::default);
            use_context_provider(Library::new);
            rsx! {}
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        dom.in_scope(ScopeId::APP, || {
            let mut library = consume_context::<Library>();
            library.rows.set(Some(Vec::new()));
            library.tail.set(Tail::More);
            library.load();
            assert!(!library.at_the_end.cloned());
            library.loading.set(false);
            library.load_more();
            library.load();
            assert!(library.at_the_end.cloned());
            library.start();
            assert!(
                !library.at_the_end.cloned(),
                "another shelf begins at its top"
            );
        });
    }

    #[test]
    fn a_change_elsewhere_loads_the_shelf_once_when_the_reader_returns() {
        fn app() -> Element {
            use_app();
            use_context_provider(Settings::default);
            use_context_provider(Library::new);
            rsx! {}
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        dom.in_scope(ScopeId::APP, || {
            consume_context::<Nav>().go(Screen::Stats);
            let library = consume_context::<Library>();
            library.heard(Change::Everything);
            library.heard(Change::Everything);
        });
        settle(&mut dom);
        assert_eq!(loads(&dom), 0, "nobody sees it");
        for _ in 0..2 {
            dom.in_scope(ScopeId::APP, || {
                consume_context::<Nav>().go(Screen::Library);
                consume_context::<Library>().returned();
            });
            settle(&mut dom);
        }
        assert_eq!(loads(&dom), 1, "and only if something changed");
        dom.in_scope(ScopeId::APP, || {
            consume_context::<Library>().heard(Change::Everything);
        });
        assert_eq!(loads(&dom), 2, "an open one at once");
    }
}
