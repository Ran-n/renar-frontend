/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:13.486150
+ Revised: 	2026/12/24 09:41:13.486150
*/

//! What the library screen has loaded. It lives above the screen, so coming back to it shows the shelf at once.

use dioxus::prelude::*;
use futures_util::future::join;
use renar_model_library::Entry;
use renar_platform_api::{Api, ApiError, LibraryFilter, PAGE};
use renar_ui_shared::{Nav, Screen};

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
    pub unread: Signal<i64>,
    more: Signal<bool>,
    fetching: Signal<bool>,
    /// Counts loads: an older one that answers late is dropped.
    load: Signal<u64>,
    /// How far the shelf was scrolled, to come back to.
    pub scrolled: Signal<f64>,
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
            scrolled: Signal::new(0.0),
        }
    }

    /// The screen was opened: what is loaded stays on screen while it is brought up to date.
    pub fn open(self) {
        self.refresh();
    }

    /// Changes what is asked for and loads it afresh.
    pub fn change(mut self, edit: impl FnOnce(&mut LibraryFilter)) {
        edit(&mut self.filter.write());
        self.rows.set(None);
        self.scrolled.set(0.0);
        self.refresh();
    }

    /// Loads the first page and the unread count.
    pub fn refresh(mut self) {
        let api = consume_context::<Api>();
        let nav = consume_context::<Nav>();
        let load = *self.load.peek() + 1;
        self.load.set(load);
        self.problem.set(None);
        dioxus::core::spawn_forever(async move {
            let filter = self.filter.peek().clone();
            let (page, unread) = join(api.library(&filter, 0), api.unread()).await;
            if *self.load.peek() != load {
                return;
            }
            if let Ok(unread) = unread {
                self.unread.set(i64::from(unread));
            }
            match page {
                Ok(rows) => self.show(rows),
                Err(ApiError::SignedOut) => {
                    api.sign_out();
                    nav.go(Screen::SignIn);
                }
                Err(error) => self.problem.set(Some(error)),
            }
        });
    }

    fn show(mut self, rows: Vec<Entry>) {
        self.more.set(rows.len() == PAGE);
        if self.rows.peek().as_ref() != Some(&rows) {
            self.rows.set(Some(rows));
        }
    }

    fn append(mut self, page: Vec<Entry>) {
        self.more.set(page.len() == PAGE);
        self.rows.write().get_or_insert_default().extend(page);
    }

    /// Loads the next page once the reader nears the end of the shelf.
    pub fn load_more(mut self) {
        if !*self.more.peek() || *self.fetching.peek() {
            return;
        }
        self.fetching.set(true);
        let api = consume_context::<Api>();
        let load = *self.load.peek();
        dioxus::core::spawn_forever(async move {
            let filter = self.filter.peek().clone();
            let offset = self.rows.peek().as_ref().map_or(0, Vec::len);
            let page = api.library(&filter, offset).await;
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
