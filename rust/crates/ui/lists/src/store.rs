/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:32.179724
+ Revised: 	2026/12/25 14:19:36.154858
*/

//! The reader's lists as the screen has loaded them.

use dioxus::prelude::*;
use renar_model_api::TitleList;
use renar_platform_api::{Api, ApiError, Page};
use renar_ui_shared::{Toasts, Words, refill};

use crate::Tail;
use crate::saving::{Saving, is_over, use_saving};

/// The question on top of the lists.
#[derive(Debug, Clone, PartialEq)]
pub enum Asking {
    /// What to do with a list.
    Menu(TitleList),
    /// The name of a new one.
    New,
    /// Another name.
    Rename(TitleList),
    /// Whether to delete one.
    Delete(TitleList),
}

/// The screen's state.
#[derive(Clone, Copy, PartialEq)]
pub struct Lists {
    /// The lists loaded; `None` while the first page is on its way.
    pub rows: Signal<Option<Vec<TitleList>>>,
    /// The last load failed.
    pub failed: Signal<bool>,
    /// What follows the last row.
    pub tail: Signal<Tail>,
    /// The question that is open.
    pub asking: Signal<Option<Asking>>,
    /// Sends what the reader changes.
    pub saving: Saving,
    /// Counts loads: an older one that answers late is dropped.
    load: CopyValue<u64>,
}

/// The lists, on their way.
pub fn use_lists() -> Lists {
    let lists = Lists {
        rows: use_signal(|| None),
        failed: use_signal(|| false),
        tail: use_signal(Tail::default),
        asking: use_signal(|| None),
        saving: use_saving(),
        load: use_hook(|| CopyValue::new(0)),
    };
    use_hook(|| lists.load());
    lists
}

/// As many pages as hold `open` lists, at least one.
async fn pages(api: Api, open: usize) -> Result<Page<TitleList>, ApiError> {
    let mut all = api.lists(0).await?;
    while all.more && all.rows.len() < open {
        let next = api.lists(all.rows.len()).await?;
        add(&mut all.rows, next.rows);
        all.more = next.more;
    }
    Ok(all)
}

/// Adds a page to the rows above it. A list that moved down between two answers is there once.
fn add(rows: &mut Vec<TitleList>, page: Vec<TitleList>) {
    for list in page {
        if !rows.iter().any(|known| known.id == list.id) {
            rows.push(list);
        }
    }
}

impl Lists {
    /// Loads again every page that is open. What is on screen stays until it is there.
    pub fn load(mut self) {
        let load = self.load.cloned() + 1;
        self.load.set(load);
        let open = self.rows.peek().as_ref().map_or(0, Vec::len);
        let work = pages(consume_context::<Api>(), open);
        self.saving.stay(async move {
            let page = work.await;
            if self.load.cloned() != load {
                return;
            }
            match page {
                Ok(page) => {
                    self.failed.set(false);
                    self.tail.set(Tail::after(&page));
                    refill(self.rows, page.rows);
                }
                Err(error) if is_over(&error) => {}
                Err(error) => {
                    tracing::warn!(%error, "could not load the lists");
                    self.not_loaded();
                }
            }
        });
    }

    /// The lists on screen stay, and a line says that they may be old.
    fn not_loaded(mut self) {
        if self.rows.peek().is_none() {
            self.failed.set(true);
            return;
        }
        if *self.tail.peek() == Tail::Loading {
            self.tail.set(Tail::Failed);
        }
        let words = consume_context::<Words>();
        consume_context::<Toasts>().complain(words.tr("Could not load lists"));
    }

    /// Starts again after a load failed.
    pub fn retry(mut self) {
        self.failed.set(false);
        self.rows.set(None);
        self.load();
    }

    /// Loads the next page, if there is one to ask for.
    pub fn load_more(mut self) {
        if !self.tail.peek().can_load() {
            return;
        }
        self.tail.set(Tail::Loading);
        let load = self.load.cloned();
        let from = self.rows.peek().as_ref().map_or(0, Vec::len);
        let api = consume_context::<Api>();
        self.saving.stay(async move {
            let page = api.lists(from).await;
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
                    tracing::warn!(%error, "the next lists didn't load");
                    self.tail.set(Tail::Failed);
                }
            }
        });
    }

    /// Asks something, in place of what was asked.
    pub fn ask(mut self, asking: Asking) {
        self.asking.set(Some(asking));
    }

    /// Closes the question.
    pub fn close(mut self) {
        self.asking.set(None);
    }

    /// Sends a change, then closes the question that led to it and loads the lists as they are now.
    pub fn save<T: 'static>(self, work: impl Future<Output = Result<T, ApiError>> + 'static) {
        self.saving.run(work, move |_| {
            self.close();
            self.load();
        });
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::TitleList;

    use super::add;

    #[test]
    fn a_list_on_two_pages_is_shown_once() {
        let list = |id| TitleList {
            id,
            ..TitleList::default()
        };
        let mut rows = vec![list(3), list(2)];
        add(&mut rows, vec![list(2), list(1)]);
        let ids: Vec<_> = rows.iter().map(|list| list.id).collect();
        assert_eq!(ids, [3, 2, 1]);
    }
}
