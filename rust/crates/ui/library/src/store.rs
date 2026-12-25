/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:13.486150
+ Revised: 	2026/12/25 01:56:08.279882
*/

//! What the library screen has loaded. It lives above the screen.

use std::collections::HashSet;

use dioxus::prelude::*;
use futures_util::future::join;
use futures_util::{StreamExt, TryStreamExt, stream};
use renar_model_api::Entry;
use renar_model_i18n::Lang;
use renar_platform_api::{Api, ApiError, LibraryFilter, Page, Span};
use renar_ui_shared::{Nav, Screen, Words};

/// Entries asked for at a time: what the server allows a free account.
const PAGE: usize = 60;
/// Pages asked for together when several are open.
const AT_ONCE: usize = 6;

const fn span(from: usize) -> Span {
    Span { from, size: PAGE }
}

/// As many pages as hold `open` entries, at least one.
async fn pages(
    api: &Api,
    filter: &LibraryFilter,
    lang: Lang,
    open: usize,
) -> Result<Page<Entry>, ApiError> {
    let starts = (0..open.max(1)).step_by(PAGE);
    let pages: Vec<_> = stream::iter(starts.map(|from| api.library(filter, lang, span(from))))
        .buffered(AT_ONCE)
        .try_collect()
        .await?;
    Ok(joined(pages))
}

/// `pages` as one. An entry that moved from a page to the next between two answers is there once.
fn joined(pages: Vec<Page<Entry>>) -> Page<Entry> {
    let more = pages.last().is_some_and(|page| page.more);
    let mut known = HashSet::new();
    let rows = pages.into_iter().flat_map(|page| page.rows);
    let rows = rows.filter(|entry| known.insert(entry.id)).collect();
    Page { rows, more }
}

/// The library's state, shared through the context.
#[derive(Clone, Copy)]
pub struct Library {
    /// What is asked for.
    pub filter: Signal<LibraryFilter>,
    /// The rows loaded; None while the first page is on its way.
    pub rows: Signal<Option<Vec<Entry>>>,
    /// Why the first page didn't come.
    pub problem: Signal<Option<ApiError>>,
    /// Unread notifications.
    pub unread: Signal<i32>,
    more: Signal<bool>,
    fetching: Signal<bool>,
    /// Counts loads: an older one that answers late is dropped.
    load: Signal<u64>,
}

impl Library {
    /// An empty library; call where its signals should live.
    #[must_use]
    pub fn new() -> Self {
        Self {
            filter: Signal::default(),
            rows: Signal::new(None),
            problem: Signal::new(None),
            unread: Signal::new(0),
            more: Signal::new(false),
            fetching: Signal::new(false),
            load: Signal::new(0),
        }
    }

    /// The screen was built, once a session: nothing of an earlier account's is left on it.
    pub fn open(mut self) {
        self.unread.set(0);
        self.change(|filter| *filter = LibraryFilter::default());
    }

    /// Changes what is asked for and loads it afresh.
    pub fn change(mut self, edit: impl FnOnce(&mut LibraryFilter)) {
        edit(&mut self.filter.write());
        self.rows.set(None);
        self.refresh();
    }

    /// Loads again every page that is open, and the unread count. What is on screen stays until all of it is there, so
    /// nobody loses their place.
    pub fn refresh(mut self) {
        let api = consume_context::<Api>();
        let nav = consume_context::<Nav>();
        let lang = consume_context::<Words>().lang();
        let load = *self.load.peek() + 1;
        self.load.set(load);
        self.problem.set(None);
        dioxus::core::spawn_forever(async move {
            let filter = self.filter.peek().clone();
            let open = self.rows.peek().as_ref().map_or(0, Vec::len);
            let (page, unread) = join(pages(&api, &filter, lang, open), api.unread()).await;
            if *self.load.peek() != load {
                return;
            }
            if let Ok(unread) = unread {
                self.unread.set(unread);
            }
            match page {
                Ok(page) => self.show(page),
                Err(ApiError::SessionOver) => {}
                Err(error) if error.is_signed_out() => {
                    api.sign_out();
                    nav.go(Screen::SignIn);
                }
                Err(error) => self.problem.set(Some(error)),
            }
        });
    }

    fn show(mut self, page: Page<Entry>) {
        self.more.set(page.more);
        if self.rows.peek().as_ref() != Some(&page.rows) {
            self.rows.set(Some(page.rows));
        }
    }

    fn append(mut self, page: Page<Entry>) {
        self.more.set(page.more);
        self.rows.write().get_or_insert_default().extend(page.rows);
    }

    /// Loads the next page once the reader nears the end of the shelf.
    pub fn load_more(mut self) {
        if !*self.more.peek() || *self.fetching.peek() {
            return;
        }
        self.fetching.set(true);
        let api = consume_context::<Api>();
        let lang = consume_context::<Words>().lang();
        let load = *self.load.peek();
        dioxus::core::spawn_forever(async move {
            let filter = self.filter.peek().clone();
            let from = self.rows.peek().as_ref().map_or(0, Vec::len);
            let page = api.library(&filter, lang, span(from)).await;
            self.fetching.set(false);
            if *self.load.peek() != load {
                return;
            }
            match page {
                Ok(page) => self.append(page),
                Err(error) => {
                    tracing::warn!(%error, "the next page didn't load; scrolling asks again");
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
    use renar_model_api::Entry;
    use renar_platform_api::Page;

    use super::joined;

    fn page(ids: impl IntoIterator<Item = i64>) -> Page<Entry> {
        let entry = |id: i64| {
            serde_json::from_value(serde_json::json!({
                "id": id, "media_type": "film", "title": "Winter Meridian", "display_title": "Winter Meridian",
                "status": "watching", "episodes_watched": 0, "is_favorite": false,
                "created_at": "2026-12-24T20:00:00Z", "updated_at": "2026-12-24T20:00:00Z"
            }))
            .expect("a library entry")
        };
        Page {
            rows: ids.into_iter().map(entry).collect(),
            more: false,
        }
    }

    #[test]
    fn an_entry_that_moved_between_two_pages_is_shown_once() {
        let first = Page {
            more: true,
            ..page([5, 4, 3])
        };
        let all = joined(vec![first, page([3, 2, 1])]);
        let ids: Vec<_> = all.rows.iter().map(|entry| entry.id).collect();
        assert_eq!((ids, all.more), (vec![5, 4, 3, 2, 1], false));
    }
}
