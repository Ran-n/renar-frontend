/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.605464
+ Revised: 	2026/12/28 06:59:49.950294
*/

//! What Upcoming shows and how it gets it. It lives as long as the screen, which stays built until the reader signs out.

use dioxus::core::{ScopeId, current_scope_id};
use dioxus::prelude::*;
use futures_util::future::join;
use jiff::ZonedDateTime;
use jiff::civil::Date;
use renar_model_api::UpcomingItem;
use renar_model_i18n::Lang;
use renar_platform_api::{ApiError, UpcomingFilter};
use renar_platform_settings::Settings;
use renar_ui_shared::{Account, Change, Nav, Screen, Words, spawn_in, use_changes};

use crate::filters::{self, AT_FIRST};
use crate::history::Pages;

/// What came for a filter, kept to show at once when it is picked again the same day in the same language.
#[derive(Debug, Clone, PartialEq)]
pub struct Kept {
    /// The filter it is of.
    pub filter: UpcomingFilter,
    /// What is to come.
    pub items: Option<Vec<UpcomingItem>>,
    /// The newest of what is out, as the server lists it: the newest first.
    pub window: Option<Vec<UpcomingItem>>,
}

/// What makes a kept list an old one: every countdown is of a day, and every title in a language.
type Setting = (Date, Lang);

/// The state of the screen, shared with its parts through the context.
#[derive(Clone, Copy, PartialEq)]
pub struct Upcoming {
    /// What is asked for.
    pub filter: Signal<UpcomingFilter>,
    /// What is to come, the soonest first; None while it is on its way.
    pub items: Signal<Option<Vec<UpcomingItem>>>,
    /// Why there is nothing to show.
    pub problem: Signal<Option<ApiError>>,
    /// What is out already, the oldest first.
    pub past: Signal<Vec<UpcomingItem>>,
    /// Whether the past is on screen. It is asked for ahead, so that it shows at once.
    pub revealed: Signal<bool>,
    /// The reader tried to scroll past the top, which is when the way to the past shows.
    pub sought: Signal<bool>,
    /// More of the past is on its way.
    pub fetching: Signal<bool>,
    /// There is no more of the past to ask for.
    pub finished: Signal<bool>,
    /// Counts the lists: another filter or another day starts a new one, at its top.
    pub list: Signal<u64>,
    pub(crate) pages: CopyValue<Pages>,
    pub(crate) kept: CopyValue<Vec<Kept>>,
    /// Counts the loads: an older one that answers late is dropped.
    pub(crate) load: CopyValue<u64>,
    /// What the list on screen is of.
    pub(crate) shown: CopyValue<Option<(UpcomingFilter, Setting)>>,
    pub(crate) is_open: Memo<bool>,
    /// Whose filter this is, once it is known.
    reader: CopyValue<Option<i64>>,
    /// The reader picked a filter: what was saved doesn't replace it.
    picked: CopyValue<bool>,
    scope: ScopeId,
}

/// The screen's state, loading by itself: when the screen opens, and when another filter is picked.
pub fn use_upcoming() -> Upcoming {
    let nav = use_context::<Nav>();
    let account = use_context::<Account>();
    let is_open = use_memo(move || {
        let layers = nav.layers();
        layers
            .iter()
            .any(|layer| layer.open && layer.screen == Screen::Upcoming)
    });
    let upcoming = use_context_provider(|| Upcoming::new(is_open));
    // before the load, so the first one already asks with the reader's filter
    use_effect(move || {
        if let Some(user) = account.user() {
            upcoming.belongs_to(user.id);
        }
    });
    use_effect(move || {
        let filter = *upcoming.filter.read();
        if is_open() {
            upcoming.load(filter);
        }
    });
    use_changes(move |change| upcoming.heard(&change));
    upcoming
}

impl Upcoming {
    fn new(is_open: Memo<bool>) -> Self {
        Self {
            filter: Signal::new(AT_FIRST),
            items: Signal::new(None),
            problem: Signal::new(None),
            past: Signal::new(Vec::new()),
            revealed: Signal::new(false),
            sought: Signal::new(false),
            fetching: Signal::new(false),
            finished: Signal::new(false),
            list: Signal::new(0),
            pages: CopyValue::new(Pages::default()),
            kept: CopyValue::new(Vec::new()),
            load: CopyValue::new(0),
            shown: CopyValue::new(None),
            is_open,
            reader: CopyValue::new(None),
            picked: CopyValue::new(false),
            scope: current_scope_id(),
        }
    }

    /// Runs `work` for as long as the screen is built, whichever part of it asked.
    pub fn run(self, work: impl Future<Output = ()> + 'static) {
        spawn_in(self.scope, work);
    }

    fn belongs_to(mut self, reader: i64) {
        if *self.reader.peek() == Some(reader) {
            return;
        }
        self.reader.set(Some(reader));
        let settings = consume_context::<Settings>();
        let filter = *self.filter.peek();
        if *self.picked.peek() {
            filters::save(filter, &settings, reader);
            return;
        }
        let saved = filters::saved(&settings, reader);
        if filter != saved {
            self.filter.set(saved);
        }
    }

    /// Changes the filter, and remembers it.
    pub fn pick(mut self, filter: UpcomingFilter) {
        if *self.filter.peek() == filter {
            return;
        }
        self.picked.set(true);
        self.filter.set(filter);
        if let Some(reader) = *self.reader.peek() {
            filters::save(filter, &consume_context::<Settings>(), reader);
        }
    }

    /// Asks again after a failure.
    pub fn retry(self) {
        let filter = *self.filter.peek();
        self.load(filter);
    }

    /// Asks for what is to come, and for the newest of the past beside it. The list on screen stays until the answer
    /// comes; another filter starts with what it last showed.
    fn load(mut self, filter: UpcomingFilter) {
        let load = *self.load.peek() + 1;
        self.load.set(load);
        self.problem.set(None);
        let lang = consume_context::<Words>().lang();
        let (before, now) = (*self.shown.peek(), (ZonedDateTime::now().date(), lang));
        if before.is_none_or(|(_, then)| then != now) {
            self.kept.write().clear();
        }
        if before != Some((filter, now)) {
            self.shown.set(Some((filter, now)));
            self.start(filter);
        }
        self.run(async move {
            join(self.load_items(filter, load), self.load_window(filter)).await;
        });
    }

    /// Starts a new list with what was kept for `filter`.
    fn start(mut self, filter: UpcomingFilter) {
        let kept = self
            .kept
            .peek()
            .iter()
            .find(|kept| kept.filter == filter)
            .cloned();
        let (items, window) = kept.map_or((None, None), |kept| (kept.items, kept.window));
        *self.list.write() += 1;
        self.items.set(items);
        self.revealed.set(false);
        self.sought.set(false);
        self.fetching.set(false);
        self.show_window(window);
    }

    /// Follows what other screens did to the library. What else it means for the list comes with the next load, when the
    /// screen opens.
    fn heard(self, change: &Change) {
        match change {
            Change::Removed(entry) => self.drop_entry(*entry),
            Change::Entry(entry) => {
                let asked = self.filter.peek().status;
                if asked.is_some_and(|status| status != entry.status) {
                    self.drop_entry(entry.id);
                }
            }
            Change::Everything if *self.is_open.peek() => self.retry(),
            Change::Everything => {}
        }
    }

    /// Takes the releases of a title that no longer belongs here off the screen.
    fn drop_entry(mut self, entry: i64) {
        self.kept.write().clear();
        let is_of = |item: &UpcomingItem| item.item_id == entry;
        if self.items.peek().iter().flatten().any(is_of) {
            self.items
                .write()
                .iter_mut()
                .for_each(|items| items.retain(|item| !is_of(item)));
        }
        if self.past.peek().iter().any(is_of) {
            self.past.write().retain(|item| !is_of(item));
        }
    }
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_model_api::UpcomingItem;
    use renar_model_i18n::Lang;
    use renar_platform_settings::Settings;
    use renar_ui_shared::Words;
    use renar_ui_shared::testing::{settle, use_app};

    use super::{AT_FIRST, Kept, Upcoming, use_upcoming};

    /// Keeps a list and shows it, as a load that was answered does.
    fn answer(mut upcoming: Upcoming) {
        let items = Some(vec![UpcomingItem::default()]);
        upcoming.items.set(items.clone());
        upcoming.kept.write().push(Kept {
            filter: AT_FIRST,
            items,
            window: None,
        });
    }

    #[test]
    fn titles_in_another_language_are_not_shown_again() {
        fn app() -> Element {
            use_app();
            use_context_provider(Settings::default);
            use_upcoming();
            rsx! {}
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        let shows = |dom: &mut VirtualDom| {
            dom.in_scope(ScopeId::APP, || consume_context::<Upcoming>().retry());
            settle(dom);
            dom.in_scope(ScopeId::APP, || {
                consume_context::<Upcoming>().items.peek().is_some()
            })
        };
        assert!(!shows(&mut dom));
        dom.in_scope(ScopeId::APP, || answer(consume_context()));
        assert!(shows(&mut dom), "a refresh that fails keeps it");
        dom.in_scope(ScopeId::APP, || {
            consume_context::<Words>().speak(Lang::Galician);
        });
        assert!(!shows(&mut dom));
    }
}
