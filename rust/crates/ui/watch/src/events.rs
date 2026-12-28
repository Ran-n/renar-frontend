/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.842262
+ Revised: 	2026/12/28 09:28:27.587940
*/

//! The list of an entry's or an episode's rewatches: each with its date to change, and a button that removes it.

use dioxus::prelude::*;
use renar_model_api::{RatingsSummary, WatchEvent};
use renar_platform_api::{Api, ApiError, Part, Watch, When};
use renar_ui_shared::{Dialog, Icon, IconButton, Loading, Symbol, Words, said_of, use_words};

use crate::date::{DateLine, NOT_CHANGED};
use crate::{Moment, change, complain, moment_text};

#[derive(Clone, Copy, PartialEq)]
struct History {
    entry: i64,
    part: Part,
    /// `None` while they load.
    events: Signal<Option<Result<Vec<WatchEvent>, ApiError>>>,
    /// A change is on its way: a second press must not repeat it.
    saving: Signal<bool>,
    onchanged: EventHandler<RatingsSummary>,
    /// Counts loads: an older one that answers late is dropped.
    load: CopyValue<u32>,
}

impl History {
    async fn load(mut self) {
        let load = self.load.cloned() + 1;
        self.load.set(load);
        let answer = consume_context::<Api>()
            .watch_events(self.entry, self.part)
            .await;
        if self.load.cloned() != load || answer.as_ref().is_err_and(renar_ui_auth::ended) {
            return;
        }
        // the first watch isn't a rewatch: removing it here would leave the title watched without a watch
        let rewatches = answer.map(|mut events| {
            events.retain(|event| !event.is_initial);
            events
        });
        self.events.set(Some(rewatches));
    }

    fn redate(self, event: i64, when: When) {
        let entry = self.entry;
        self.write(NOT_CHANGED, move |api| async move {
            api.set_watch_date(entry, Watch::Event(event), &when).await
        });
    }

    fn remove(self, event: i64) {
        let entry = self.entry;
        self.write(
            "Could not remove that rewatch. Please try again.",
            move |api| async move { api.remove_watch(entry, event).await },
        );
    }

    fn write<F>(mut self, failed: &'static str, write: impl FnOnce(Api) -> F + 'static)
    where
        F: Future<Output = Result<RatingsSummary, ApiError>> + 'static,
    {
        if *self.saving.peek() {
            return;
        }
        self.saving.set(true);
        spawn(async move {
            let done = change(self.entry, write).await;
            self.saving.set(false);
            match done {
                Ok(summary) => {
                    self.onchanged.call(summary);
                    self.load().await;
                }
                Err(error) => complain(&error, Some(consume_context::<Words>().tr(failed))),
            }
        });
    }
}

/// The dialog with every rewatch of `part` of the entry `entry`, the newest first. Drawing it opens it; `onchanged` gets
/// how the entry is after each change.
#[component]
pub fn WatchEvents(
    entry: i64,
    part: Part,
    title: String,
    onchanged: EventHandler<RatingsSummary>,
    onclose: EventHandler,
) -> Element {
    let words = use_words();
    let history = History {
        entry,
        part,
        events: use_signal(|| None),
        saving: use_signal(|| false),
        onchanged,
        load: use_hook(|| CopyValue::new(0)),
    };
    use_future(move || history.load());
    rsx! {
        Dialog { title, onclose,
            actions: rsx! {
                button { class: "text", r#type: "button", onclick: move |_| onclose.call(()), {words.tr("Close")} }
            },
            div { class: "watch-events",
                match &*history.events.read() {
                    None => rsx! { Loading {} },
                    Some(Err(_)) => rsx! { p { class: "dim", {words.tr("Could not load rewatches")} } },
                    Some(Ok(events)) if events.is_empty() => rsx! { p { class: "dim", {words.tr("No rewatches yet")} } },
                    Some(Ok(events)) => rsx! {
                        for event in events.iter() {
                            Rewatch { key: "{event.id}", history, id: event.id,
                                when: Moment { at: event.watched_at, offset: event.utc_offset_minutes },
                            }
                        }
                    },
                }
            }
        }
    }
}

/// One rewatch. Its delete button asks in its place first.
#[component]
fn Rewatch(history: History, id: i64, when: Moment) -> Element {
    let words = use_words();
    let mut asking = use_signal(|| false);
    let said = moment_text(when, words);
    rsx! {
        div { class: "watch-event",
            if asking() {
                span { class: "watch-grow", {words.tr("Remove this rewatch?")} }
                IconButton { symbol: Symbol::Clear, label: "Cancel", onclick: move |_| asking.set(false) }
                button { class: "icon-button watch-danger", r#type: "button", title: words.tr("Remove"),
                    aria_label: said_of(words.tr("Remove"), &said), onclick: move |_| history.remove(id),
                    Icon { symbol: Symbol::Delete }
                }
            } else {
                div { class: "watch-grow",
                    DateLine { when, compact: true, saving: (history.saving)(), onpick: move |when| history.redate(id, when) }
                }
                IconButton { symbol: Symbol::Delete, label: "Remove this rewatch", of: said, onclick: move |_| asking.set(true) }
            }
        }
    }
}
