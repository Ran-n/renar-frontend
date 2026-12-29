/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:30.130263
+ Revised: 	2026/12/29 20:30:02.493741
*/

//! What Home has loaded. It lives as long as its screen, which stays built while the reader is elsewhere.

mod hints;
mod marking;

use std::collections::HashMap;
use std::time::Duration;

use dioxus::prelude::*;
use futures_util::future::join;
use renar_model_api::{Entry, Status, User};
use renar_platform_api::{Api, ApiError, LibraryFilter, Span};
use renar_ui_auth::Asked;
use renar_ui_shared::{
    Account, Change, Nav, Screen, Theme, Toasts, Words, spawn_in, use_changes, use_words,
};

use crate::colours::ProgressColours;
use crate::merge::merged;
use crate::progress::{MOST, USUAL_HEIGHT};
use crate::session::{is_over, take_over};

/// Waits before the first load is tried again, while there is nothing to show.
const RETRIES: [Duration; 3] = [
    Duration::from_secs(2),
    Duration::from_secs(5),
    Duration::from_secs(10),
];

/// Home's state, shared with its parts through the context.
#[derive(Clone, Copy, PartialEq)]
pub struct Home {
    /// What is under way, the last watched first; `None` while the first load is on its way.
    pub rows: Signal<Option<Vec<Entry>>>,
    /// Why the first load didn't come, once it is no longer tried.
    pub problem: Signal<Option<ApiError>>,
    /// The window's height in pixels.
    pub height: Signal<i32>,
    /// What the cards are painted with.
    pub colours: Memo<ProgressColours>,
    /// Whether it is the open screen.
    open: Memo<bool>,
    /// The entries being marked.
    busy: Signal<Vec<i64>>,
    /// What each book became on screen, by title; `None` for nothing. Asked for once.
    hints: Signal<HashMap<i64, Option<&'static str>>>,
    /// Counts loads: an older one that answers late is dropped.
    load: Signal<u64>,
    words: Words,
}

/// Home's state, loaded on each visit and after every change.
pub fn use_home() -> Home {
    let (nav, account, words) = (use_context::<Nav>(), use_context::<Account>(), use_words());
    let theme = use_context::<Signal<Theme>>();
    let look = use_memo(move || theme.read().look());
    let home = Home {
        rows: use_signal(|| None),
        problem: use_signal(|| None),
        height: use_signal(|| USUAL_HEIGHT),
        colours: use_memo(move || ProgressColours::of(&look.read(), account.user().as_ref())),
        open: use_memo(move || is_open(nav)),
        busy: use_signal(Vec::new),
        hints: use_signal(HashMap::new),
        load: use_signal(|| 0),
        words,
    };
    use_effect(move || {
        let _ = words.lang(); // the titles are in the reader's language
        if home.is_open() {
            home.refresh();
        }
    });
    use_changes(move |change| home.hear(&change));
    home
}

fn is_open(nav: Nav) -> bool {
    let layers = nav.layers();
    layers
        .iter()
        .any(|layer| layer.open && layer.screen == Screen::Home)
}

/// The account and what is under way, asked for at once.
async fn fetch(words: Words) -> Result<(User, Vec<Entry>), ApiError> {
    let api = consume_context::<Api>();
    let filter = LibraryFilter {
        status: Some(Status::Watching),
        last_watched_first: true,
        ..LibraryFilter::default()
    };
    let span = Span {
        from: 0,
        size: MOST,
    };
    let (user, page) = join(api.me(), api.library(&filter, words.lang(), span)).await;
    if let (Err(_), Err(error)) = (&user, &page) {
        tracing::warn!(%error, "the list of Home didn't load either");
    }
    Ok((user?, page?.rows))
}

impl Home {
    /// Whether it is the open screen; the caller is redrawn when it changes.
    pub fn is_open(self) -> bool {
        *self.open.read()
    }

    /// Whether the entry `id` is being marked; the caller is redrawn when that changes.
    pub fn is_busy(self, id: i64) -> bool {
        self.busy.read().contains(&id)
    }

    /// Loads everything again. What is on screen stays until the answer.
    pub fn refresh(mut self) {
        let load = *self.load.peek() + 1;
        self.load.set(load);
        if self.problem.peek().is_some() {
            self.problem.set(None);
        }
        spawn_in(self.load.origin_scope(), self.keep_trying(load));
    }

    async fn keep_trying(mut self, load: u64) {
        let mut waits = RETRIES.into_iter();
        loop {
            let asked = Asked::now();
            let answer = fetch(self.words).await;
            if self.is_old(load) {
                return;
            }
            let error = match answer {
                Ok((user, rows)) => {
                    take_over(asked, &user);
                    return self.show(rows);
                }
                Err(error) => error,
            };
            if is_over(&error) {
                return;
            }
            tracing::warn!(%error, "the screen Home didn't load");
            if self.has_rows() {
                return self.say_it_is_old();
            }
            let Some(wait) = waits.next() else {
                return self.problem.set(Some(error));
            };
            renar_platform_time::sleep(wait).await;
            // whoever left finds a new load on their return
            if self.is_old(load) || !*self.open.peek() {
                return;
            }
        }
    }

    fn is_old(self, load: u64) -> bool {
        *self.load.peek() != load
    }

    fn has_rows(self) -> bool {
        self.rows.peek().is_some()
    }

    fn show(mut self, rows: Vec<Entry>) {
        if self.rows.peek().as_ref() != Some(&rows) {
            self.rows.set(Some(rows));
        }
    }

    fn say_it_is_old(self) {
        if *self.open.peek() {
            let text = self.words.tr("Could not refresh the list");
            consume_context::<Toasts>().complain(text);
        }
    }

    /// Takes a change made here or on another screen.
    fn hear(mut self, change: &Change) {
        let rows = self
            .rows
            .peek()
            .as_ref()
            .and_then(|rows| merged(rows, change));
        if let Some(rows) = rows {
            self.rows.set(Some(rows));
        }
        if *self.open.peek() {
            self.refresh();
        }
    }
}
