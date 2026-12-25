/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:42.857652
+ Revised: 	2026/12/25 10:20:10.258529
*/

//! Lists that come by the page: the first at once, the next ones as the reader scrolls to them.

use std::collections::HashSet;

use dioxus::prelude::*;
use futures_util::{StreamExt, TryStreamExt, stream};
use renar_platform_api::{ApiError, Page};
use renar_ui_auth::ended;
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
    /// Whether it is on its way.
    pub(crate) fetching: Signal<bool>,
    /// Counts loads and changes: an answer from before the last one is dropped.
    turn: Signal<u64>,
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
        }
    }

    /// Makes every answer still on its way a late one.
    fn begin(mut self) -> u64 {
        let turn = *self.turn.peek() + 1;
        self.turn.set(turn);
        self.fetching.set(false);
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
        self.rows.set(None);
        self.asked.set(0);
        self.more.set(false);
        self.stuck.set(None);
    }

    /// Forgets all but the first page.
    pub fn fold(mut self) {
        if *self.asked.peek() <= S::SIZE {
            return;
        }
        self.begin();
        if let Some(rows) = self.rows.write().as_mut() {
            rows.truncate(S::SIZE);
        }
        self.asked.set(S::SIZE);
        self.more.set(true);
    }

    /// Loads every open page again. What is on screen stays until all of it is there, so nobody loses their place.
    pub fn refresh(mut self) {
        let turn = self.begin();
        self.problem.set(None);
        spawn(async move {
            let answer = self.open_pages().await;
            if *self.turn.peek() != turn {
                return;
            }
            match answer {
                Ok(all) => self.show(all),
                Err(error) => self.fail(error),
            }
        });
    }

    async fn open_pages(self) -> Result<Joined<S::Row>, ApiError> {
        let starts = (0..(*self.asked.peek()).max(1)).step_by(S::SIZE);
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

    /// Loads the next page, when there is one and it isn't on its way.
    pub fn load_more(mut self) {
        if !*self.more.peek() || *self.fetching.peek() {
            return;
        }
        self.fetching.set(true);
        self.stuck.set(None);
        let turn = *self.turn.peek();
        spawn(async move {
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
    }

    fn append(mut self, page: Page<S::Row>) {
        *self.asked.write() += page.rows.len();
        self.more.set(page.more);
        let mut rows = self.rows.write();
        let rows = rows.get_or_insert_default();
        let mut known = rows.iter().filter_map(S::id).collect();
        rows.extend(fresh::<S>(page.rows, &mut known));
    }

    /// Changes the rows that are loaded.
    pub fn edit(mut self, change: impl FnOnce(&mut Vec<S::Row>)) {
        self.begin();
        if let Some(rows) = self.rows.write().as_mut() {
            change(rows);
        }
    }

    /// Takes out the row with `id`, which the server no longer has: the next page starts one earlier.
    pub fn remove(mut self, id: i64) {
        self.edit(|rows| rows.retain(|row| S::id(row) != Some(id)));
        let asked = self.asked.peek().saturating_sub(1);
        self.asked.set(asked);
    }

    /// Takes out every row: the server has none left.
    pub fn clear(mut self) {
        self.edit(Vec::clear);
        self.asked.set(0);
        self.more.set(false);
        self.stuck.set(None);
    }
}

#[cfg(test)]
mod tests {
    use renar_platform_api::{ApiError, Page};

    use super::{Source, joined};

    #[derive(Clone, Copy, PartialEq)]
    struct Named;
    #[derive(Clone, Copy, PartialEq)]
    struct Unnamed;

    impl Source for Named {
        type Row = i64;
        const SIZE: usize = 3;

        async fn page(self, _: usize) -> Result<Page<i64>, ApiError> {
            Err(ApiError::Unreachable)
        }

        fn id(row: &i64) -> Option<i64> {
            Some(*row)
        }
    }

    impl Source for Unnamed {
        type Row = i64;
        const SIZE: usize = 3;

        async fn page(self, _: usize) -> Result<Page<i64>, ApiError> {
            Err(ApiError::Unreachable)
        }

        fn id(_: &i64) -> Option<i64> {
            None
        }
    }

    fn pages() -> Vec<Page<i64>> {
        let page = |rows, more| Page { rows, more };
        vec![page(vec![5, 4, 3], true), page(vec![3, 2], false)]
    }

    #[test]
    fn a_row_that_moved_between_two_pages_is_shown_once_and_still_counted() {
        let all = joined::<Named>(pages());
        assert_eq!(
            (all.rows, all.asked, all.more),
            (vec![5, 4, 3, 2], 5, false)
        );
    }

    #[test]
    fn rows_nobody_can_tell_apart_are_all_shown() {
        assert_eq!(joined::<Unnamed>(pages()).rows, [5, 4, 3, 3, 2]);
    }
}
