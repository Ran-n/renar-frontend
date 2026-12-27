/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 06:31:23.389048
+ Revised: 	2026/12/27 06:31:23.389048
*/

//! Opens the page of a title whose address on renar.app was pressed somewhere else. The address waits while nobody is
//! signed in, or while a new reader is being welcomed.

use dioxus::prelude::*;
use renar_model_api::{Details, Kind};
use renar_platform_api::Api;
use renar_ui_shared::{Nav, Opening, Screen, Toasts, Words};

/// The title waiting to be opened.
#[derive(Clone, Copy)]
pub struct Waiting(Signal<Option<i64>>);

impl Waiting {
    /// Asks the system whether the app was opened with an address since the last time.
    pub fn look(mut self) {
        if let Some(title) = renar_platform_links::take_opened() {
            self.0.set(Some(title));
        }
    }
}

/// Provides [`Waiting`], and opens what it holds as soon as somebody is inside.
pub fn use_links() {
    let mut waiting = use_context_provider(|| Waiting(Signal::new(None)));
    let nav = use_context::<Nav>();
    use_effect(move || {
        if !nav.is_inside() {
            return;
        }
        let Some(title) = *waiting.0.read() else {
            return;
        };
        waiting.0.set(None);
        spawn(open(title));
    });
}

/// Opens the page of `title`, unless it is the open one.
async fn open(title: i64) {
    let words = consume_context::<Words>();
    match consume_context::<Api>().details(title, words.lang()).await {
        Ok(details) => {
            let nav = consume_context::<Nav>();
            if !nav.shows_title(details.id) {
                nav.go(Screen::Title(Box::new(opening(details))));
            }
        }
        Err(error) => {
            tracing::warn!(%error, title, "couldn't open the title of a link");
            consume_context::<Toasts>().complain(words.tr("Could not load this title"));
        }
    }
}

fn opening(details: Details) -> Opening {
    Opening {
        kind: Kind::from(details.kind),
        title_id: Some(details.id),
        name: details.title,
        poster: details.poster_url,
        entry: None,
        isbn: None,
    }
}
