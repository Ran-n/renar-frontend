/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:32.179724
+ Revised: 	2026/12/28 09:32:47.036995
*/

//! The reader's lists as the screen has loaded them.

use dioxus::prelude::*;
use renar_model_api::TitleList;
use renar_platform_api::{Api, ApiError, Page};
use renar_ui_shared::{Toasts, Words, refill};

use crate::Tail;
use crate::saving::{Saving, is_over, told, use_saving};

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
    /// Counts what was asked and closed: the answer to a save closes only the question it was sent from.
    question: CopyValue<u64>,
    /// Counts loads: an older one that answers late is dropped.
    load: CopyValue<u64>,
    /// The newest load hasn't answered.
    loading: CopyValue<bool>,
    /// The reader reached the end while a load was on its way: the next page follows it.
    at_the_end: CopyValue<bool>,
}

/// The lists, on their way.
pub fn use_lists() -> Lists {
    let lists = Lists {
        rows: use_signal(|| None),
        failed: use_signal(|| false),
        tail: use_signal(Tail::default),
        asking: use_signal(|| None),
        saving: use_saving(),
        question: use_hook(|| CopyValue::new(0)),
        load: use_hook(|| CopyValue::new(0)),
        loading: use_hook(|| CopyValue::new(false)),
        at_the_end: use_hook(|| CopyValue::new(false)),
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
        self.loading.set(true);
        if *self.tail.peek() == Tail::Loading {
            self.at_the_end.set(true); // it takes the place of the next page
        }
        let open = self.rows.peek().as_ref().map_or(0, Vec::len);
        let work = pages(consume_context::<Api>(), open);
        self.saving.stay(async move {
            let page = work.await;
            if self.load.cloned() != load {
                return;
            }
            self.loading.set(false);
            let has_next = self.at_the_end.replace(false) && page.is_ok();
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
            if has_next {
                self.load_more();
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
        if self.loading.cloned() {
            self.at_the_end.set(true);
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
        self.question += 1;
        self.asking.set(Some(asking));
    }

    /// Closes the question.
    pub fn close(mut self) {
        self.question += 1;
        self.asking.set(None);
    }

    /// Sends a change, then closes the question that led to it, if it is still open, and loads the lists as they are now.
    pub fn save<T: 'static>(self, work: impl Future<Output = Result<T, ApiError>> + 'static) {
        let question = self.question.cloned();
        self.saving.run(work, move |_| {
            if self.question.cloned() == question {
                self.close();
            }
            self.load();
        });
    }

    /// Sends a deletion, whatever else is on its way, and loads the lists as they are then. Its question closed with the
    /// answer, so it can't be sent twice.
    pub fn delete(self, work: impl Future<Output = Result<(), ApiError>> + 'static) {
        let deleted = told(work);
        self.saving.stay(async move {
            if deleted.await.is_some() {
                self.load();
            }
        });
    }
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_model_api::TitleList;
    use renar_ui_shared::testing::{settle, use_app};
    use tokio::sync::oneshot;

    use super::{Asking, Lists, Tail, add, use_lists};

    /// The lists, and the way to answer the save that was sent from the question of a new one.
    fn saving() -> (VirtualDom, Lists, oneshot::Sender<()>) {
        fn app() -> Element {
            use_app();
            let lists = use_lists();
            use_context_provider(|| lists);
            rsx! {}
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        settle(&mut dom);
        let (answer, answered) = oneshot::channel();
        let lists = dom.in_scope(ScopeId::APP, || {
            let lists = consume_context::<Lists>();
            lists.ask(Asking::New);
            lists.save(async move {
                answered.await.expect("an answer");
                Ok(())
            });
            lists
        });
        settle(&mut dom);
        (dom, lists, answer)
    }

    fn asking(dom: &VirtualDom, lists: &Lists) -> Option<Asking> {
        dom.in_scope(ScopeId::APP, || lists.asking.peek().clone())
    }

    #[test]
    fn a_save_closes_the_question_it_was_sent_from() {
        let (mut dom, lists, answer) = saving();
        assert_eq!(asking(&dom, &lists), Some(Asking::New));
        answer.send(()).expect("somebody waits");
        settle(&mut dom);
        assert_eq!(asking(&dom, &lists), None);
    }

    #[test]
    fn a_save_leaves_a_question_opened_meanwhile() {
        let (mut dom, lists, answer) = saving();
        dom.in_scope(ScopeId::APP, || {
            lists.close();
            lists.ask(Asking::New); // even the same one
        });
        answer.send(()).expect("somebody waits");
        settle(&mut dom);
        assert_eq!(asking(&dom, &lists), Some(Asking::New));
    }

    /// It was dropped without a word.
    #[test]
    fn a_list_is_deleted_while_something_else_is_saved() {
        let (mut dom, lists, _answer) = saving();
        let (sent, was_sent) = oneshot::channel();
        dom.in_scope(ScopeId::APP, || {
            lists.delete(async move {
                sent.send(()).expect("the test waits");
                Ok(())
            });
        });
        settle(&mut dom);
        assert_eq!(was_sent.blocking_recv(), Ok(()));
    }

    /// A next page asked for from the lists that are being loaded again could leave a gap.
    #[test]
    fn the_next_page_waits_for_a_load_and_follows_it() {
        let (dom, mut lists, _answer) = saving();
        dom.in_scope(ScopeId::APP, || {
            lists.tail.set(Tail::More);
            lists.load_more();
            assert_eq!(*lists.tail.peek(), Tail::Loading);
            lists.load();
            assert!(lists.at_the_end.cloned(), "it took the page's place");
            lists.at_the_end.set(false);
            lists.tail.set(Tail::More);
            lists.load_more();
            assert!(lists.at_the_end.cloned());
            assert_eq!(*lists.tail.peek(), Tail::More, "nothing was asked yet");
        });
    }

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
