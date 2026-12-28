/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.837305
+ Revised: 	2026/12/28 07:30:17.995730
*/

//! Linking an entry the catalog didn't know (typed by hand, or left unmatched by an import) to one it does.

use std::collections::BTreeMap;

use dioxus::prelude::*;
use renar_model_api::{Credits, EntryChange, Found};
use renar_model_i18n::fill;
use renar_platform_api::Api;
use renar_ui_shared::{
    Dialog, Field, IconButton, Loading, Picture, Problem, Symbol, symbol_of, use_words,
};
use renar_ui_talk::is_over;
use renar_ui_watch::change;

use crate::page::{Answer, Page, use_this_page, words};

/// The search and what it found.
#[derive(Clone, Copy, PartialEq)]
struct Search {
    page: Page,
    text: Signal<String>,
    /// `None` before the first search; the error's words when it failed.
    found: Signal<Option<Answer<Vec<Found>>>>,
    /// Why the search or the link failed.
    problem: Signal<String>,
    /// Counts the searches: only the newest one's answer is shown.
    round: Signal<u32>,
    linking: Signal<bool>,
}

impl Search {
    fn run(mut self) {
        let text = self.text.peek().trim().to_owned();
        if text.is_empty() || *self.linking.peek() {
            return;
        }
        self.problem.set(String::new());
        self.found.set(Some(Answer::Waiting));
        self.round += 1;
        let round = *self.round.peek();
        spawn(async move {
            let answer = consume_context::<Api>()
                .search(&text, self.page.kind(), words().lang())
                .await;
            if *self.round.peek() != round {
                return;
            }
            match answer {
                Ok(found) => self.found.set(Some(Answer::Came(found))),
                Err(error) if is_over(&error) => {}
                Err(error) => {
                    self.found.set(Some(Answer::Failed));
                    self.problem.set(words().error(&error));
                }
            }
        });
    }

    fn link(mut self, found: Found) {
        let Some(entry) = self.page.entry_id().filter(|_| !*self.linking.peek()) else {
            return;
        };
        self.linking.set(true);
        self.problem.set(String::new());
        spawn(async move {
            let write = EntryChange {
                title_id: Some(Some(found.id)),
                ..EntryChange::default()
            };
            let linked = change(entry, move |api| async move {
                api.change_entry(entry, &write).await
            })
            .await;
            self.linking.set(false);
            match linked {
                Ok(entry) => {
                    self.page.say(fill(
                        words().tr(r#"Linked to "{title}""#),
                        &[("title", &found.title)],
                    ));
                    self.page.entry.set(Some(entry));
                    self.page.start_over();
                    self.page.close();
                }
                Err(error) if is_over(&error) => {}
                Err(error) => self.problem.set(words().error(&error)),
            }
        });
    }
}

impl Page {
    /// Loads everything of the title the entry is linked to now.
    fn start_over(mut self) {
        self.details.set(Answer::Waiting);
        self.credits.set(Credits::default());
        self.links.set(Vec::new());
        self.seasons.set(BTreeMap::new());
        self.season.set(None);
        self.load();
    }
}

/// The dialog. It searches for the entry's own name at once.
#[component]
pub fn Relink() -> Element {
    let words = use_words();
    let page = use_this_page();
    let search = Search {
        page,
        text: use_signal(|| page.name()),
        found: use_signal(|| None),
        problem: use_signal(String::new),
        round: use_signal(|| 0),
        linking: use_signal(|| false),
    };
    use_hook(|| search.run());
    let close = move || {
        if !*search.linking.peek() {
            page.close();
        }
    };
    let linking = (search.linking)();
    rsx! {
        Dialog { title: words.tr("Link to catalog"), onclose: move |()| close(),
            actions: rsx! {
                button { class: "text", r#type: "button", disabled: linking, onclick: move |_| close(), {words.tr("Close")} }
            },
            form { class: "title-search",
                onsubmit: move |event| {
                    event.prevent_default();
                    search.run();
                },
                Field { label: "Search", value: search.text, disabled: linking, first: true }
                IconButton { symbol: Symbol::Search, label: "Search", onclick: move |_| search.run() }
            }
            if !search.problem.read().is_empty() {
                Problem { text: (search.problem)() }
            }
            div { class: if linking { "title-found title-busy" } else { "title-found" }, aria_busy: linking,
                match &*search.found.read() {
                    Some(Answer::Waiting) => rsx! { Loading {} },
                    Some(Answer::Came(found)) if found.is_empty() => rsx! { p { class: "dim", {words.tr("No matches found")} } },
                    Some(Answer::Came(found)) => rsx! {
                        for found in found {
                            Match { key: "{found.id}", search, found: found.clone() }
                        }
                    },
                    _ => rsx! {},
                }
            }
        }
    }
}

#[component]
fn Match(search: Search, found: Found) -> Element {
    let year = found
        .year
        .map(|year| format!(" ({year})"))
        .unwrap_or_default();
    let (title, poster) = (found.title.clone(), found.poster_url.clone());
    let symbol = symbol_of(found.kind.into());
    rsx! {
        button { class: "title-match", r#type: "button", disabled: (search.linking)(),
            onclick: move |_| search.link(found.clone()),
            div { class: "title-match-poster", Picture { path: poster, fallback: symbol } }
            span { dir: "auto", "{title}{year}" }
        }
    }
}
