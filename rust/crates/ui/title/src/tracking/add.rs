/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.007575
+ Revised: 	2026/12/27 23:47:12.621716
*/

//! Putting a title in the library.

use dioxus::prelude::*;
use renar_model_api::{NewEntry, Status};
use renar_model_i18n::fill;
use renar_platform_api::Api;
use renar_ui_shared::{Change, Changes, IconButton, Symbol};
use renar_ui_watch::{complain, finish};

use super::StatusPicker;
use crate::facts::startable;
use crate::page::{Job, Page, use_this_page, words};

/// The status to start with and the button that adds the title.
#[component]
pub fn Add() -> Element {
    let page = use_this_page();
    let mut picked = use_signal(|| Status::WantToWatch);
    // the details may say that the series goes on after "Finished" was picked
    let status = startable(page.kind(), page.show_status().as_deref(), picked());
    let adding = page.is_busy(Job::Add);
    rsx! {
        div { class: "title-actions",
            StatusPicker { chosen: status, owned: false, disabled: adding, onpick: move |status| picked.set(status) }
            span { class: "title-add", aria_busy: adding,
                IconButton {
                    symbol: Symbol::Add, label: "Add to library",
                    onclick: move |_| page.once(Job::Add, page.add(status)),
                }
            }
        }
    }
}

impl Page {
    /// What is known of the title so far. The server completes the rest from the catalog itself, so nobody waits for the
    /// details.
    fn new_entry(self, status: Status) -> NewEntry {
        let (opening, details) = (self.opening.peek(), self.details.peek());
        let details = details.came();
        let poster = opening.poster.clone();
        NewEntry {
            media_type: opening.kind,
            title_id: opening.title_id,
            title: Some(opening.name.clone()),
            year: details.and_then(|details| details.year),
            poster_url: poster.or_else(|| details.and_then(|details| details.poster_url.clone())),
            runtime_minutes: details.and_then(|details| details.runtime_minutes),
            total_episodes: details.and_then(|details| details.total_episodes),
            genres: details.map(|details| details.genres.clone()),
            page_count: None,
            authors: None,
            url: None,
            status: Some(status),
            rating: None,
            notes: None,
            current_season: None,
            current_episode: None,
            episodes_watched: None,
            pages_read: None,
            edition_pages: None,
            edition_id: None,
            isbn: None,
            language: None,
            is_favorite: None,
        }
    }

    /// Adds the title, to the end even when the reader leaves.
    async fn add(mut self, status: Status) {
        let new = self.new_entry(status);
        let (api, changes) = (consume_context::<Api>(), consume_context::<Changes>());
        let adding = finish(async move {
            let added = api.add_entry(&new).await;
            if let Ok(entry) = &added {
                changes.note(Change::Entry(Box::new(entry.clone())));
            }
            added
        });
        match adding.await {
            Some(Ok(entry)) => {
                self.entry.set(Some(entry));
                let text = words().tr(r#"Added "{title}" to your library"#);
                self.say(fill(text, &[("title", &self.shown_name())]));
                self.read_again().await;
            }
            Some(Err(error)) => complain(&error, None),
            None => {}
        }
    }
}
