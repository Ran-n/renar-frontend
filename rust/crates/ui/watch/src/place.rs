/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:48.019306
+ Revised: 	2026/12/25 10:20:10.906992
*/

//! Where something was watched, chosen in the page: what it was seen on and the platform it came from are two choices, and
//! pressing a chosen one again clears it.

mod known;
mod marks;
mod picker;
mod services;

use dioxus::core::{ScopeId, current_scope_id};
use dioxus::prelude::*;
use renar_model_api::{RatingsSummary, WatchScreen};
use renar_platform_api::{Api, Watch};
use renar_ui_shared::{Icon, Words, spawn_in, use_words};

use crate::{Place, change, complain};
use known::{Known, Services};
pub use marks::PlaceMarks;
use marks::{Marks, look_of, names};
use picker::Platforms;

/// One watch's place while it is being chosen.
#[derive(Clone, Copy, PartialEq)]
struct Choosing {
    entry: i64,
    watch: Watch,
    /// As the reader left it: saved, or on its way.
    shown: Signal<Place>,
    /// As the server has it.
    stored: Signal<Place>,
    saving: Signal<bool>,
    services: Signal<Option<Services>>,
    onsaved: EventHandler<RatingsSummary>,
    /// The place itself, which outlives its choices.
    scope: ScopeId,
}

impl Choosing {
    /// Chooses a screen, or clears it when it is the chosen one.
    fn pick_screen(self, screen: WatchScreen) {
        let now = *self.shown.peek();
        let screen = (now.screen != Some(screen)).then_some(screen);
        self.pick(Place { screen, ..now });
    }

    /// Chooses a platform, or clears it when it is the chosen one.
    fn pick_platform(self, platform: i64) {
        let now = *self.shown.peek();
        let provider = (now.provider != Some(platform)).then_some(platform);
        self.pick(Place { provider, ..now });
    }

    /// Shows `place` at once and saves it behind that. Only one save is on its way at a time: what is pressed meanwhile
    /// is sent together when it ends, so the last press always wins. The tile that was pressed may be gone before that.
    fn pick(mut self, place: Place) {
        self.shown.set(place);
        if *self.saving.peek() {
            return;
        }
        self.saving.set(true);
        spawn_in(self.scope, async move {
            self.save_shown().await;
            self.saving.set(false);
        });
    }

    /// Saves until the server has what is shown, or a save fails.
    async fn save_shown(self) {
        while *self.shown.peek() != *self.stored.peek() {
            if !self.save().await {
                return;
            }
        }
    }

    async fn save(mut self) -> bool {
        let (entry, watch, place) = (self.entry, self.watch, *self.shown.peek());
        let write = move |api: Api| async move { api.set_watch_place(entry, watch, place).await };
        match change(entry, write).await {
            Ok(summary) => {
                if let Some(platform) = place
                    .provider
                    .filter(|_| place.provider != self.stored.peek().provider)
                {
                    known::note_used(platform);
                }
                self.stored.set(place);
                self.onsaved.call(summary);
                true
            }
            Err(error) => {
                // what was pressed meanwhile was never sent: all of it goes
                let stored = *self.stored.peek();
                self.shown.set(stored);
                let failed = "Could not save where you watched it — please try again.";
                complain(&error, Some(consume_context::<Words>().tr(failed)));
                false
            }
        }
    }

    /// Takes over a place that changed elsewhere.
    fn follow(mut self, place: Place) {
        if !*self.saving.peek() && *self.stored.peek() != place {
            self.stored.set(place);
            self.shown.set(place);
        }
    }

    /// Brings the platforms, for the name on the chip. Without them it says "Streaming", which is still right.
    async fn name_platform(mut self, known: Known) {
        if self.services.peek().is_some() || self.shown.peek().provider.is_none() {
            return;
        }
        match known.ask().await {
            Ok(services) => self.services.set(Some(services)),
            Err(error) => tracing::warn!(%error, "the watch's platform couldn't be named"),
        }
    }
}

/// The place of `watch`, and under it, once pressed, the choices. They stay open while they are pressed.
#[component]
pub fn WatchPlace(
    entry: i64,
    watch: Watch,
    place: Place,
    onsaved: EventHandler<RatingsSummary>,
) -> Element {
    let known = use_root_context(Known::default);
    let choosing = Choosing {
        entry,
        watch,
        shown: use_signal(|| place),
        stored: use_signal(|| place),
        saving: use_signal(|| false),
        services: use_signal(|| known.now()),
        onsaved,
        scope: use_hook(current_scope_id),
    };
    let mut open = use_signal(|| false);
    use_effect(use_reactive((&place,), move |(place,)| {
        choosing.follow(place);
    }));
    use_future(move || choosing.name_platform(known.clone()));
    rsx! {
        Chip { choosing, open: open(), onclick: move |()| open.toggle() }
        if open() {
            div { class: "watch-choices",
                Screens { choosing }
                Platforms { choosing }
            }
        }
    }
}

#[component]
fn Chip(choosing: Choosing, open: bool, onclick: EventHandler) -> Element {
    let words = use_words();
    let place = (choosing.shown)();
    let services = (choosing.services)();
    let [platform, screen] = names(place, services.as_ref(), words);
    let said = [&platform, &screen]
        .into_iter()
        .flatten()
        .cloned()
        .collect::<Vec<_>>()
        .join(" · ");
    let ask = words.tr("Where you watched it");
    let label = if said.is_empty() {
        ask.to_owned()
    } else {
        format!("{ask}: {said}")
    };
    let name = platform
        .or(screen)
        .unwrap_or_else(|| words.tr("Where?").to_owned());
    rsx! {
        button { class: "watch-chip", r#type: "button", title: label.clone(), aria_label: label, aria_expanded: open,
            onclick: move |_| onclick.call(()),
            Marks { place, services, size: 20, span { {name} } }
        }
    }
}

#[component]
fn Screens(choosing: Choosing) -> Element {
    let words = use_words();
    let chosen = choosing.shown.read().screen;
    rsx! {
        h3 { {words.tr("Screen")} }
        div { class: "watch-screens",
            for (screen , (symbol , name)) in WatchScreen::ALL.map(|screen| (screen, look_of(screen))) {
                button { key: "{name}", class: "watch-tile", r#type: "button", aria_pressed: chosen == Some(screen),
                    onclick: move |_| choosing.pick_screen(screen),
                    Icon { symbol, size: 22 }
                    span { {words.tr(name)} }
                }
            }
        }
    }
}

#[cfg(test)]
mod tests;
