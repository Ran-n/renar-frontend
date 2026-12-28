/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:43.774305
+ Revised: 	2026/12/28 12:03:42.366068
*/

//! Loading a discussion, page by page.

use dioxus::prelude::*;
use renar_model_api::Comment;
use renar_platform_api::{Api, ApiError, Order, Page, Thread};
use renar_ui_watch::complain;

use super::order;
use super::rows::{is_same_page, joined, rate_mine};
use super::store::{Rated, Talk};
use crate::failure::is_over;

/// The first pages of a discussion, one after another, and how many comments the server gave in them.
struct Pages {
    page: Page<Comment>,
    counted: usize,
}

/// As many pages of `thread` as hold `open` comments, at least one.
async fn pages(
    api: &Api,
    (thread, order): (&Thread, Order),
    open: usize,
) -> Result<Pages, ApiError> {
    let mut page = api.comments_by(thread, order, 0).await?;
    let mut counted = page.rows.len();
    while page.more && counted < open {
        let next = api.comments_by(thread, order, counted).await?;
        counted += next.rows.len();
        page = Page {
            more: next.more && !next.rows.is_empty(),
            rows: joined(page.rows, next.rows),
        };
    }
    Ok(Pages { page, counted })
}

impl Talk {
    /// A load starts, and the ones before it no longer count. Its number, and that of the edits so far.
    fn begin(mut self) -> (u32, u32) {
        let load = self.load.cloned() + 1;
        self.load.set(load);
        self.owed.set(None); // the server has it, and this answer too
        (load, self.edits.cloned())
    }

    /// Loads the first page again. What is on screen stays until it is there.
    pub fn reload(self) {
        let (load, edits) = self.begin();
        self.home.run(async move {
            let (api, thread, order) =
                (consume_context::<Api>(), self.thread(), self.order.cloned());
            let answer = api.comments_by(&thread, order, 0).await;
            if self.load.cloned() != load {
                return; // the newer load shows its own
            }
            match answer {
                Ok(_) if self.edits.cloned() != edits => self.reload(), // it may be from before the edit
                Ok(page) => self.show(page, order),
                Err(error) => self.failed(error),
            }
        });
    }

    /// Loads again every page that is open. What is on screen stays until all of it is there, so nobody loses their
    /// place; what the reader is writing isn't part of it.
    pub fn refresh(mut self) {
        self.outdated.set(true); // for a reload that takes its place
        let (load, edits) = self.begin();
        self.home.run(async move {
            let (api, thread, order) =
                (consume_context::<Api>(), self.thread(), self.order.cloned());
            let counted = self.counted.cloned();
            // when every page was open, a comment added after the last one is brought too
            let open = counted + usize::from(!*self.more.peek());
            let answer = pages(&api, (&thread, order), open).await;
            if self.load.cloned() != load {
                return;
            }
            match answer {
                // the reader opened another page meanwhile, or changed what an earlier one says
                Ok(_) if self.counted.cloned() > counted || self.edits.cloned() != edits => {
                    self.refresh();
                }
                Ok(pages) => self.show_all(pages, order),
                Err(error) => self.failed(error),
            }
        });
    }

    fn show_all(mut self, Pages { page, counted }: Pages, order: Order) {
        self.counted.set(counted);
        self.more.set(page.more);
        self.put(page.rows, order);
    }

    fn show(mut self, page: Page<Comment>, order: Order) {
        let shown = self.rows.write().take().unwrap_or_default();
        let is_same = !self.outdated.cloned()
            && self.shown_order.cloned() == order
            && is_same_page(&page.rows, &shown);
        let mut rows = page.rows;
        if is_same && shown.len() > rows.len() {
            rows.extend(shown.into_iter().skip(rows.len()));
        } else {
            self.counted.set(rows.len());
            self.more.set(page.more);
        }
        self.put(rows, order);
    }

    /// The discussion is `rows` now, which came in `order`.
    fn put(mut self, mut rows: Vec<Comment>, order: Order) {
        if let Some(Rated(rating)) = self.owed.take() {
            rate_mine(&mut rows, rating);
        }
        self.outdated.set(false);
        self.shown_order.set(order);
        self.problem.set(None);
        if self.rows.peek().as_ref() != Some(&rows) {
            self.rows.set(Some(rows));
        }
        if self.wants_page.replace(false) {
            self.load_more();
        }
    }

    /// What is on screen stays, in the order it came in: the button says that one again, and it is the one remembered.
    fn turn_back(mut self) {
        self.wants_page.set(false);
        let shown = self.shown_order.cloned();
        if *self.order.peek() != shown {
            self.order.set(shown);
            order::save(shown);
        }
    }

    fn failed(mut self, error: ApiError) {
        let has_some = self
            .rows
            .peek()
            .as_ref()
            .is_some_and(|rows| !rows.is_empty());
        if has_some {
            self.turn_back();
            complain(&error, None);
        } else if !is_over(&error) {
            self.problem.set(Some(error));
        }
    }

    /// The reader asked again for a first page that failed.
    pub fn retry(mut self) {
        self.problem.set(None);
        self.rows.set(None);
        self.reload();
    }

    /// Loads the page after the ones on screen. A failure leaves the button to ask again.
    pub fn load_more(mut self) {
        if *self.paging.peek() || !*self.more.peek() {
            return;
        }
        let order = self.shown_order.cloned();
        if *self.order.peek() != order {
            self.wants_page.set(true); // the one after the first page of the other order, once that is there
            return;
        }
        self.paging.set(true);
        let (load, from, edits) = (
            self.load.cloned(),
            self.counted.cloned(),
            self.edits.cloned(),
        );
        self.home.run(async move {
            let (api, thread) = (consume_context::<Api>(), self.thread());
            let answer = api.comments_by(&thread, order, from).await;
            self.paging.set(false);
            let is_next = self.load.cloned() == load
                && self.counted.cloned() == from
                && self.edits.cloned() == edits;
            match answer {
                Err(error) => complain(&error, None),
                Ok(page) if is_next => self.append(page),
                // a load brought other pages meanwhile: the one after those; or the reader's rating is another
                Ok(_) => self.load_more(),
            }
        });
    }

    fn append(mut self, page: Page<Comment>) {
        self.counted.with_mut(|counted| *counted += page.rows.len());
        self.more.set(page.more);
        let shown = self.rows.write().take().unwrap_or_default();
        self.rows.set(Some(joined(shown, page.rows)));
    }
}

#[cfg(test)]
mod tests;
