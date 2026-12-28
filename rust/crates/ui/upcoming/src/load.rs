/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.487221
+ Revised: 	2026/12/28 06:59:49.824227
*/

//! Upcoming's questions to the server: what is to come, and what came out before it.

use dioxus::prelude::*;
use renar_model_api::UpcomingItem;
use renar_platform_api::{Api, ApiError, UpcomingFilter};
use renar_ui_shared::{Toasts, Words};

use crate::history::{Pages, once};
use crate::store::{Kept, Upcoming};

/// How much of the past is asked for ahead: more than most readers scroll through.
const WINDOW: usize = 100;
/// How much each press on "Load older" asks for after that.
const PAGE: usize = 20;
/// Where the past ends on this screen: a phone can't draw much more at once.
const MOST: usize = 500;

impl Upcoming {
    pub(crate) async fn load_items(mut self, filter: UpcomingFilter, load: u64) {
        let lang = consume_context::<Words>().lang();
        let answer = consume_context::<Api>().upcoming(filter, lang).await;
        let over = answer.as_ref().is_err_and(is_over);
        if over || *self.load.peek() != load {
            return;
        }
        match answer {
            Ok(items) => {
                let items = Some(once(items));
                self.keep(filter, |kept| kept.items.clone_from(&items));
                if *self.items.peek() != items {
                    self.items.set(items);
                }
            }
            Err(error) => self.failed(error),
        }
    }

    /// A list on screen stays, with word that it is an old one.
    fn failed(mut self, error: ApiError) {
        if self.items.peek().is_none() {
            self.problem.set(Some(error));
            return;
        }
        tracing::warn!(%error, "couldn't refresh the upcoming list");
        if *self.is_open.peek() {
            let text = consume_context::<Words>().tr("Could not refresh the list");
            consume_context::<Toasts>().complain(text);
        }
    }

    /// Asks for the newest of the past ahead of the reader, unless they are already reading it: replacing it would lose
    /// the pages loaded since.
    pub(crate) async fn load_window(mut self, filter: UpcomingFilter) {
        if *self.revealed.peek() || *self.fetching.peek() {
            return;
        }
        let list = *self.list.peek();
        self.fetching.set(true);
        let lang = consume_context::<Words>().lang();
        let answer = consume_context::<Api>()
            .already_out(filter, lang, (None, WINDOW))
            .await;
        let over = answer.as_ref().is_err_and(is_over);
        if over || *self.list.peek() != list {
            return;
        }
        self.fetching.set(false);
        match answer {
            Ok(window) => {
                self.keep(filter, |kept| kept.window = Some(window.clone()));
                // it may be on screen by now, from what was kept
                if !*self.revealed.peek() {
                    self.show_window(Some(window));
                }
            }
            Err(error) => tracing::warn!(%error, "the past didn't load; \"Load older\" asks again"),
        }
    }

    /// Takes `window`, the newest first, as all that is known of the past; None when nothing is.
    pub(crate) fn show_window(mut self, window: Option<Vec<UpcomingItem>>) {
        let is_all = window.as_ref().is_some_and(|window| window.len() < WINDOW);
        let mut pages = Pages::default();
        let mut past = pages.take(window.unwrap_or_default());
        past.reverse();
        self.pages.set(pages);
        self.finished.set(is_all);
        if *self.past.peek() != past {
            self.past.set(past);
        }
    }

    /// Shows the past that is waiting, or asks for the page before it.
    pub fn load_older(mut self) {
        if !*self.revealed.peek() && !self.past.peek().is_empty() {
            self.revealed.set(true);
            return;
        }
        if *self.fetching.peek() || *self.finished.peek() {
            return;
        }
        self.fetching.set(true);
        let (list, filter) = (*self.list.peek(), *self.filter.peek());
        self.run(async move {
            let (api, lang) = (consume_context::<Api>(), consume_context::<Words>().lang());
            let mut pages = self.pages.peek().clone();
            let ask = async |before: Option<String>| {
                api.already_out(filter, lang, (before.as_deref(), PAGE))
                    .await
            };
            let answer = pages.older(ask).await;
            let over = answer.as_ref().is_err_and(is_over);
            if over || *self.list.peek() != list {
                return; // another list is on screen: these aren't its rows
            }
            self.fetching.set(false);
            match answer {
                Ok(page) => self.put_before(page, pages),
                Err(error) => {
                    let text = consume_context::<Words>().error(&error);
                    consume_context::<Toasts>().complain(text);
                }
            }
        });
    }

    /// Puts `page`, the newest first, above the past on screen.
    fn put_before(mut self, mut page: Vec<UpcomingItem>, pages: Pages) {
        self.pages.set(pages);
        if page.is_empty() {
            self.finished.set(true);
            return;
        }
        page.reverse();
        let count = page.len() + self.past.peek().len();
        self.past.write().splice(0..0, page);
        self.revealed.set(true);
        self.finished.set(count >= MOST);
    }

    fn keep(mut self, filter: UpcomingFilter, change: impl FnOnce(&mut Kept)) {
        let mut all = self.kept.write();
        let at = all
            .iter()
            .position(|kept| kept.filter == filter)
            .unwrap_or_else(|| {
                all.push(Kept {
                    filter,
                    items: None,
                    window: None,
                });
                all.len() - 1
            });
        change(&mut all[at]);
    }
}

/// Whether `error` is only the end of the session: it signs out, and nothing else is to be said.
fn is_over(error: &ApiError) -> bool {
    matches!(error, ApiError::SessionOver) || renar_ui_auth::ended(error)
}
