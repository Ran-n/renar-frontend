/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.049424
+ Revised: 	2026/12/26 19:40:38.167584
*/

//! The marks on a title of the library.

use dioxus::prelude::*;
use renar_model_api::{Entry, EntryChange, Kind, Status, WatchEvent};
use renar_model_i18n::fill;
use renar_platform_api::{Api, Part, Watch};
use renar_ui_shared::{IconButton, PageProgress, Symbol, Words, use_words};
use renar_ui_watch::{HoldButton, Moment, Place, Tally, WatchDate, WatchPlace};

use super::{OpenLink, StatusPicker};
use crate::asks::Ask;
use crate::facts::{progress, progress_text};
use crate::history::summary_line;
use crate::page::{Job, Page, use_this_page, words};

#[component]
pub fn Own() -> Element {
    let page = use_this_page();
    let words = use_words();
    let Some(entry) = page.entry.read().clone() else {
        return rsx! {};
    };
    let summary = page
        .history
        .read()
        .came()
        .map(|history| history.summary)
        .unwrap_or_default();
    let line = summary_line(summary, words);
    let is_finished = entry.status == Status::Completed;
    rsx! {
        div { class: "title-actions",
            StatusPicker {
                chosen: entry.status, owned: true, round: (page.refused)(), disabled: page.is_busy(Job::Status),
                onpick: move |status| page.once(Job::Status, page.set_status(status)),
            }
            IconButton { symbol: Symbol::Delete, label: "Remove from library", onclick: move |_| page.open(Ask::Remove) }
            RewatchTitle { again: summary.rewatches, is_finished }
            OpenLink {}
        }
        if is_finished && entry.media_type == Kind::Film {
            FilmWatch { entry: entry.id }
        }
        Progress { entry }
        if let Some(line) = line {
            p { class: "title-summary", {line} }
        }
    }
}

/// Counts one more watch of the whole title; held down, it opens the ones there are.
#[component]
fn RewatchTitle(again: i32, is_finished: bool) -> Element {
    let words = use_words();
    let page = use_this_page();
    let busy = page.is_busy(Job::Rewatch);
    let label = if is_finished {
        words.tr("Tap to log a rewatch · long-press to see/remove past rewatches")
    } else {
        words.tr("Mark this as finished before rewatching it")
    };
    rsx! {
        HoldButton {
            label, class: "title-labelled", disabled: !is_finished || busy,
            onclick: move |()| page.once(Job::Rewatch, page.watch_title_again()),
            onhold: move |()| page.open(Ask::Rewatches(None)),
            Tally { count: again }
            small { {again_text(again, words)} }
        }
    }
}

/// "2×", or what the button does while there is none.
pub fn again_text(again: i32, words: Words) -> String {
    if again > 0 {
        return fill(words.tr("{n}×"), &[("n", &again.to_string())]);
    }
    words.tr("Rewatch").to_owned()
}

/// When and where a finished film was watched the last time.
#[component]
fn FilmWatch(entry: i64) -> Element {
    let page = use_this_page();
    let newest = page
        .watches
        .read()
        .as_ref()
        .map(|watches| watches.first().cloned());
    let Some(newest) = newest else { return rsx! {} };
    let watch = Watch::Of(Part::Whole);
    let when = newest.as_ref().map(|newest| Moment {
        at: newest.watched_at,
        offset: newest.utc_offset_minutes,
    });
    let place = newest.map(
        |WatchEvent {
             screen,
             provider_id,
             ..
         }| Place {
            screen,
            provider: provider_id,
        },
    );
    rsx! {
        div { class: "watch-line",
            WatchDate { entry, watch, when, onsaved: move |summary| page.take(&summary) }
            if let Some(place) = place {
                WatchPlace { entry, watch, place, onsaved: move |summary| page.take(&summary) }
            }
        }
    }
}

#[component]
fn Progress(entry: Entry) -> Element {
    let words = use_words();
    rsx! {
        if let Some(progress) = progress(&entry) {
            PageProgress { progress, kind: entry.media_type }
        }
        if let Some(text) = progress_text(&entry, words.lang()) {
            p { class: "dim title-progress", {text} }
        }
    }
}

impl Page {
    async fn set_status(mut self, status: Status) {
        let change = EntryChange {
            status: Some(Some(status)),
            ..EntryChange::default()
        };
        if !self.change_entry(change).await {
            self.refused += 1;
        }
    }

    async fn watch_title_again(self) {
        let done = self
            .send(|api: Api, of| async move { api.rewatch(of, Part::Whole).await })
            .await;
        let Some(summary) = done else { return };
        self.take(&summary);
        let text = words().tr(r#"Marked "{title}" as rewatched"#);
        self.say(fill(text, &[("title", &self.shown_name())]));
    }
}
