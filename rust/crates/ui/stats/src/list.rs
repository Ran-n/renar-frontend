/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:42.857652
+ Revised: 	2026/12/28 09:28:27.276146
*/

//! Lists that come by the page: the first at once, the next ones as the reader scrolls to them.

use std::collections::HashSet;

use dioxus::core::{Runtime, Task};
use dioxus::prelude::*;
use futures_util::{StreamExt, TryStreamExt, stream};
use renar_platform_api::{ApiError, Page};
use renar_ui_auth::ended;
use renar_ui_shared::{rows_seen, rows_wanted};
use renar_ui_watch::complain;

/// Pages asked for together when several are open.
const AT_ONCE: usize = 6;

/// Where a list is read from.
pub trait Source: Copy + PartialEq + 'static {
    /// One of its rows.
    type Row: Clone + PartialEq + 'static;
    /// Rows in a whole page.
    const SIZE: usize;

    /// The page that starts after `from` rows.
    fn page(self, from: usize) -> impl Future<Output = Result<Page<Self::Row>, ApiError>>;

    /// What tells a row from the others. A row that moved to the next page between two answers is then shown once.
    fn id(row: &Self::Row) -> Option<i64>;
}

/// The rows of a list. Under a name of its own, the derives of [`List`] ask the source to be `Copy`, not its rows.
type Rows<S> = Signal<Option<Vec<<S as Source>::Row>>>;

/// What is loaded of a list.
#[derive(Clone, Copy)]
pub struct List<S: Source> {
    source: S,
    /// The rows; `None` while the first page is on its way.
    pub rows: Rows<S>,
    /// Why the first page didn't come.
    pub problem: Signal<Option<ApiError>>,
    /// Why the next page didn't.
    pub stuck: Signal<Option<ApiError>>,
    /// How many rows the server has given, so where the next page starts.
    asked: Signal<usize>,
    /// Whether there is a next page.
    pub(crate) more: Signal<bool>,
    /// Whether the reader waits for it. During a load it is asked for only afterwards: where it starts isn't known before.
    pub(crate) fetching: Signal<bool>,
    /// Counts loads and changes: an answer from before the last one is dropped.
    turn: Signal<u64>,
    now: CopyValue<Now>,
}

/// What nobody is redrawn for.
#[derive(Default)]
struct Now {
    /// What loads, which the next load or change ends.
    task: Option<Task>,
    /// It loads the rows again, not the next page.
    is_loading: bool,
    /// How many rows the reader has come to.
    sight: usize,
}

impl<S: Source> PartialEq for List<S> {
    fn eq(&self, other: &Self) -> bool {
        self.source == other.source && self.rows == other.rows
    }
}

/// Pages put together.
struct Joined<R> {
    rows: Vec<R>,
    asked: usize,
    more: bool,
}

/// `rows` without the ones whose id is in `known`, which gets theirs.
fn fresh<S: Source>(rows: Vec<S::Row>, known: &mut HashSet<i64>) -> Vec<S::Row> {
    let is_new = |row: &S::Row| S::id(row).is_none_or(|id| known.insert(id));
    rows.into_iter().filter(is_new).collect()
}

fn joined<S: Source>(pages: Vec<Page<S::Row>>) -> Joined<S::Row> {
    let more = pages.last().is_some_and(|page| page.more);
    let asked = pages.iter().map(|page| page.rows.len()).sum();
    let rows = pages.into_iter().flat_map(|page| page.rows).collect();
    Joined {
        rows: fresh::<S>(rows, &mut HashSet::new()),
        asked,
        more,
    }
}

/// A list of `source` that lives as long as the component that calls it. It loads nothing by itself.
#[must_use]
pub fn use_list<S: Source>(source: S) -> List<S> {
    use_hook(|| List::new(source))
}

impl<S: Source> List<S> {
    /// An empty list; call it inside a component.
    #[must_use]
    pub fn new(source: S) -> Self {
        Self {
            source,
            rows: Signal::new(None),
            problem: Signal::new(None),
            stuck: Signal::new(None),
            asked: Signal::new(0),
            more: Signal::new(false),
            fetching: Signal::new(false),
            turn: Signal::new(0),
            now: CopyValue::new(Now::default()),
        }
    }

    /// Ends what is still on its way: its answer would be a late one.
    fn begin(mut self) -> u64 {
        let overtaken = {
            let mut now = self.now.write();
            now.is_loading = false;
            now.task.take()
        };
        if let Some(overtaken) = overtaken {
            overtaken.cancel();
        }
        let turn = *self.turn.peek() + 1;
        self.turn.set(turn);
        turn
    }

    /// Forgets the rows and loads the first page.
    pub fn restart(self) {
        self.forget();
        self.refresh();
    }

    /// Forgets the rows, as before the first load.
    pub fn forget(mut self) {
        self.begin();
        self.fetching.set(false);
        self.rows.set(None);
        self.asked.set(0);
        self.now.write().sight = 0;
        self.more.set(false);
        self.stuck.set(None);
    }

    /// Forgets all but the first page.
    pub fn fold(mut self) {
        self.begin();
        self.fetching.set(false);
        if *self.asked.peek() <= S::SIZE {
            return;
        }
        if let Some(rows) = self.rows.write().as_mut() {
            rows.truncate(S::SIZE);
        }
        self.asked.set(S::SIZE);
        self.more.set(true);
    }

    /// The reader scrolled it.
    pub(crate) fn saw(mut self, scrolled: &Event<ScrollData>) {
        self.now.write().sight = rows_seen(*self.asked.peek(), scrolled);
    }

    /// Loads again every page the reader has come to. What is on screen stays until all of it is there, so nobody loses
    /// their place.
    pub fn refresh(self) {
        self.load(async move { self.open_pages().await.map(Some) });
    }

    /// Loads it again only if its first page is another by now: nothing is known to have changed.
    pub fn check(self) {
        self.load(async move {
            let first = joined::<S>(vec![self.source.page(0).await?]);
            if self.begins_with(&first) {
                Ok(None)
            } else if *self.asked.peek() <= S::SIZE {
                Ok(Some(first))
            } else {
                self.open_pages().await.map(Some)
            }
        });
    }

    fn begins_with(self, first: &Joined<S::Row>) -> bool {
        let rows = self.rows.peek();
        let Some(rows) = rows.as_ref() else {
            return false;
        };
        let is_all = first.rows.len() == rows.len();
        rows.starts_with(&first.rows) && (is_all || first.more)
    }

    /// Shows what `loading` brings, if it is anything new.
    fn load(
        mut self,
        loading: impl Future<Output = Result<Option<Joined<S::Row>>, ApiError>> + 'static,
    ) {
        let turn = self.begin();
        self.problem.set(None);
        let task = spawn(async move {
            let answer = loading.await;
            if *self.turn.peek() != turn {
                return;
            }
            self.now.write().is_loading = false;
            match answer {
                Ok(Some(all)) => self.show(all),
                Ok(None) => {}
                Err(error) => self.fail(error),
            }
            if *self.fetching.peek() {
                self.fetch_next();
            }
        });
        let mut now = self.now.write();
        now.task = Some(task);
        now.is_loading = true;
    }

    async fn open_pages(self) -> Result<Joined<S::Row>, ApiError> {
        let wanted = rows_wanted(*self.asked.peek(), self.now.peek().sight, S::SIZE);
        let starts = (0..wanted.max(1)).step_by(S::SIZE);
        let pages: Vec<_> = stream::iter(starts.map(|from| self.source.page(from)))
            .buffered(AT_ONCE)
            .try_collect()
            .await?;
        Ok(joined::<S>(pages))
    }

    fn show(mut self, all: Joined<S::Row>) {
        self.asked.set(all.asked);
        self.more.set(all.more);
        self.stuck.set(None);
        if self.rows.peek().as_ref() != Some(&all.rows) {
            self.rows.set(Some(all.rows));
        }
    }

    /// Rows already on screen stay there, and the reader is told that they may be old.
    fn fail(mut self, error: ApiError) {
        if self.rows.peek().is_some() {
            complain(&error, None);
        } else if error != ApiError::SessionOver && !ended(&error) {
            self.problem.set(Some(error));
        }
    }

    /// Loads the next page, when there is one and it isn't on its way. One asked for while the list is loaded again comes
    /// after that, from where the list ends then.
    pub fn load_more(mut self) {
        if !*self.more.peek() || *self.fetching.peek() {
            return;
        }
        self.fetching.set(true);
        self.stuck.set(None);
        if !self.now.peek().is_loading {
            self.fetch_next();
        }
    }

    /// Asks for the page after the rows there are, which the reader waits for.
    fn fetch_next(mut self) {
        if !*self.more.peek() {
            self.fetching.set(false);
            return;
        }
        let turn = *self.turn.peek();
        let task = spawn(async move {
            let from = *self.asked.peek();
            let answer = self.source.page(from).await;
            if *self.turn.peek() != turn {
                return;
            }
            self.fetching.set(false);
            match answer {
                Ok(page) => self.append(page),
                Err(error) if error == ApiError::SessionOver || ended(&error) => {}
                Err(error) => {
                    tracing::warn!(%error, "the next page didn't load");
                    self.stuck.set(Some(error));
                }
            }
        });
        self.now.write().task = Some(task);
    }

    fn append(mut self, page: Page<S::Row>) {
        *self.asked.write() += page.rows.len();
        self.more.set(page.more);
        let mut rows = self.rows.write();
        let rows = rows.get_or_insert_default();
        let mut known = rows.iter().filter_map(S::id).collect();
        rows.extend(fresh::<S>(page.rows, &mut known));
    }

    /// Changes the rows that are loaded. What was on its way is from before the change, so it is asked for again.
    pub fn edit(mut self, change: impl FnOnce(&mut Vec<S::Row>)) {
        let was_loading = self.now.peek().is_loading;
        self.begin();
        if let Some(rows) = self.rows.write().as_mut() {
            change(rows);
        }
        // in the list's own scope: the row that asks may go with the change
        Runtime::current().in_scope(self.rows.origin_scope(), || {
            if was_loading {
                self.refresh();
            } else if *self.fetching.peek() {
                self.fetch_next();
            }
        });
    }

    /// Takes out the row with `id`, which the server no longer has: the next page starts one earlier.
    pub fn remove(mut self, id: i64) {
        let asked = self.asked.peek().saturating_sub(1);
        self.asked.set(asked);
        self.edit(|rows| rows.retain(|row| S::id(row) != Some(id)));
    }

    /// Takes out every row: the server has none left.
    pub fn clear(mut self) {
        self.asked.set(0);
        self.more.set(false);
        self.stuck.set(None);
        self.edit(Vec::clear);
    }
}

#[cfg(test)]
mod tests;
