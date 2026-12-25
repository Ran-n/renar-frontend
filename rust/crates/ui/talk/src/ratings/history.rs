/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.403724
+ Revised: 	2026/12/25 02:50:44.403724
*/

//! The rating of each time something was watched, the newest first, each to be changed.

use dioxus::prelude::*;
use renar_model_api::WatchEvent;
use renar_platform_api::{Api, Part, Watch};
use renar_ui_shared::{Dialog, IconButton, Loading, Symbol, Toasts, Words, use_words};
use renar_ui_watch::{Moment, WatchDate, change, moment_text};

use super::dialog::RatingDialog;
use super::scale::shown;
use crate::failure::is_over;

/// What the dialog has to show.
#[derive(Debug, Clone, PartialEq)]
enum Events {
    Loading,
    Failed,
    Loaded(Vec<WatchEvent>),
}

/// The dialog's state.
#[derive(Clone, Copy, PartialEq)]
struct History {
    entry: i64,
    part: Part,
    events: Signal<Events>,
    /// The watch whose rating is being given.
    rating: Signal<Option<WatchEvent>>,
    saving: Signal<bool>,
}

const fn moment(event: &WatchEvent) -> Moment {
    Moment {
        at: event.watched_at,
        offset: event.utc_offset_minutes,
    }
}

impl History {
    async fn load(mut self) {
        let answer = consume_context::<Api>()
            .watch_events(self.entry, self.part)
            .await;
        match answer {
            Ok(events) => self.events.set(Events::Loaded(events)),
            Err(error) if is_over(&error) => {}
            Err(error) => {
                tracing::warn!(%error, "the rating history couldn't be loaded");
                self.events.set(Events::Failed);
            }
        }
    }

    /// Rates one watch and reads them all again. One at a time: a second save meanwhile does nothing.
    fn rate(mut self, event: i64, rating: Option<i32>) {
        if *self.saving.peek() {
            return;
        }
        self.saving.set(true);
        let entry = self.entry;
        let (words, toasts) = (consume_context::<Words>(), consume_context::<Toasts>());
        spawn(async move {
            let saved = change(entry, move |api| async move {
                api.rate_watch(entry, event, rating).await
            })
            .await;
            self.saving.set(false);
            match saved {
                Ok(_) => self.load().await,
                Err(error) if is_over(&error) => {}
                Err(error) => {
                    tracing::warn!(%error, "a watch couldn't be rated");
                    toasts.complain(words.tr("Could not save rating — please try again."));
                }
            }
        });
    }
}

/// Every watch of `part` of the entry `entry` with its rating.
#[component]
pub fn RatingHistory(entry: i64, part: Part, onclose: EventHandler) -> Element {
    let words = use_words();
    let mut history = History {
        entry,
        part,
        events: use_signal(|| Events::Loading),
        rating: use_signal(|| None),
        saving: use_signal(|| false),
    };
    use_future(move || history.load());
    let events = history.events.read();
    rsx! {
        Dialog {
            title: words.tr("Rating history"), onclose,
            actions: rsx! {
                button { class: "text", r#type: "button", onclick: move |_| onclose.call(()), {words.tr("Close")} }
            },
            div { class: "talk-history",
                match &*events {
                    Events::Loading => rsx! { Loading {} },
                    Events::Failed => rsx! { p { class: "talk-none", role: "alert", {words.tr("Could not load rating history")} } },
                    Events::Loaded(events) if events.is_empty() => rsx! { p { class: "talk-none", {words.tr("No rewatches yet")} } },
                    Events::Loaded(events) => rsx! {
                        for event in events {
                            Row { key: "{event.id}", history, event: event.clone() }
                        }
                    },
                }
            }
        }
        if let Some(event) = history.rating.read().clone() {
            RatingDialog {
                title: moment_text(moment(&event), words), current: event.rating.map(shown),
                onsave: move |rating| history.rate(event.id, rating), onclose: move |()| history.rating.set(None),
            }
        }
    }
}

#[component]
fn Row(history: History, event: WatchEvent) -> Element {
    let words = use_words();
    let mut history = history;
    let is_rated = event.rating.is_some();
    let rating = event.rating.map_or_else(
        || words.tr("Unrated").to_owned(),
        |rating| rating.to_string(),
    );
    rsx! {
        div { class: "talk-watch",
            WatchDate {
                entry: history.entry, watch: Watch::Event(event.id), when: Some(moment(&event)),
                onsaved: move |_| {
                    spawn(history.load());
                },
            }
            span { class: if is_rated { "rated" }, {rating} }
            IconButton { symbol: Symbol::Edit, label: "Rate", onclick: move |_| history.rating.set(Some(event.clone())) }
        }
    }
}
