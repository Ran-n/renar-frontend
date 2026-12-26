/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.160580
+ Revised: 	2026/12/26 19:40:38.025722
*/

//! What opens on top of the page: questions before something is lost, grades, and the list of rewatches.

use std::rc::Rc;

use dioxus::prelude::*;
use renar_model_api::{Entry, Episode};
use renar_model_i18n::fill;
use renar_platform_api::Part;
use renar_ui_lists::AddToList;
use renar_ui_shared::{
    AskToRemove, Dialog, IconButton, PICTURES, Symbol, remove_from_library, use_words,
};
use renar_ui_talk::{RatingDialog, RatingHistory};
use renar_ui_watch::{WatchEvents, complain};

use crate::history::{Lots, Mark, count};
use crate::marks::spot;
use crate::page::{Job, Page, use_this_page};

use crate::pictures::{Frame, PickPicture};
use crate::relink::Relink;

/// What can be open.
#[derive(Debug, Clone, PartialEq)]
pub enum Ask {
    /// Whether the episodes skipped before the one just marked were watched too.
    Earlier(Lots),
    /// Whether the watched episodes after the one just unmarked go too.
    Later(Lots),
    UnmarkSeason,
    UnmarkShow,
    /// Whether to take the title out of the library.
    Remove,
    RateSeason(i32),
    RateEpisode(Rc<Episode>),
    /// The grade of each time an episode was watched.
    Grades(Rc<Episode>),
    /// The rewatches of an episode, or of the title.
    Rewatches(Option<Rc<Episode>>),
    List,
    Link,
    Picture(Frame),
    /// A picture, large.
    Zoom(String),
}

/// Draws what is open, if anything.
#[component]
pub fn Asked() -> Element {
    let page = use_this_page();
    let onclose = move |()| page.close();
    let ask = page.ask.read().clone();
    match ask {
        None => rsx! {},
        Some(Ask::List) => rsx! { AddToList { title: page.reference(), onclose } },
        Some(Ask::Link) => rsx! { Relink {} },
        Some(Ask::Picture(frame)) => rsx! { PickPicture { frame } },
        Some(Ask::Zoom(path)) => rsx! { Zoom { path } },
        Some(ask @ (Ask::Earlier(_) | Ask::Later(_))) => rsx! { Skipped { ask } },
        Some(ask @ (Ask::UnmarkSeason | Ask::UnmarkShow)) => rsx! { Unmark { ask } },
        Some(Ask::Remove) => rsx! { Remove {} },
        Some(Ask::RateSeason(season)) => rsx! { RateSeason { season } },
        Some(Ask::RateEpisode(episode)) => rsx! { RateEpisode { episode } },
        Some(Ask::Grades(episode)) => rsx! { Grades { episode } },
        Some(Ask::Rewatches(episode)) => rsx! { Rewatches { episode } },
    }
}

/// A question. It closes before it is answered, so it is answered once.
#[component]
fn Question(
    title: String,
    text: String,
    no: &'static str,
    yes: &'static str,
    onyes: EventHandler,
) -> Element {
    let page = use_this_page();
    rsx! {
        Dialog { title, onclose: move |()| page.close(),
            actions: rsx! {
                IconButton { symbol: Symbol::Clear, label: no, onclick: move |_| page.close() }
                IconButton { symbol: Symbol::Tick, label: yes,
                    onclick: move |_| {
                        onyes.call(());
                        page.close();
                    },
                }
            },
            p { {text} }
        }
    }
}

#[component]
fn Skipped(ask: Ask) -> Element {
    let (words, page) = (use_words(), use_this_page());
    let counted = |text: &'static str, lots: &Lots| {
        fill(words.tr(text), &[("count", &count(lots).to_string())])
    };
    match ask {
        Ask::Earlier(lots) => rsx! {
            Question {
                title: words.tr("Mark earlier episodes too?"),
                text: counted("You skipped {count} unwatched episode(s) before this one. Mark them as watched as well?", &lots),
                no: "No, just this one", yes: "Mark them too", onyes: move |()| page.run(page.catch_up(lots.clone())),
            }
        },
        Ask::Later(lots) => rsx! {
            Question {
                title: words.tr("Unmark later episodes too?"),
                text: counted("{count} later episode(s) are still marked watched. Unmark them as well?", &lots),
                no: "No, just this one", yes: "Unmark them too", onyes: move |()| page.run(page.take_back(lots.clone())),
            }
        },
        _ => rsx! {},
    }
}

#[component]
fn Unmark(ask: Ask) -> Element {
    let (words, page) = (use_words(), use_this_page());
    let is_season = ask == Ask::UnmarkSeason;
    let title = if is_season {
        words.tr("Unmark the whole season?")
    } else {
        words.tr("Unmark the whole show?")
    };
    rsx! {
        Question {
            title, text: words.tr("Its episodes lose their watch dates, ratings and rewatches."),
            no: "Cancel", yes: "Unmark",
            onyes: move |()| if is_season {
                page.once(Job::Season, page.mark_season(Mark::Unwatched));
            } else {
                page.once(Job::Show, page.mark_show(Mark::Unwatched));
            },
        }
    }
}

#[component]
fn Remove() -> Element {
    let page = use_this_page();
    let loses_marks = page.entry.read().as_ref().is_some_and(Entry::has_marks);
    rsx! {
        AskToRemove {
            name: page.shown_name(), loses_marks, onclose: move |()| page.close(),
            onremove: move |()| page.run(page.remove()),
        }
    }
}

impl Page {
    /// Takes the title out of the library. The page stays, and offers to add it.
    async fn remove(self) {
        let Some(entry) = self.entry_id() else { return };
        if let Err(error) = remove_from_library(entry).await {
            complain(&error, None);
        }
    }
}

#[component]
fn RateSeason(season: i32) -> Element {
    let (words, page) = (use_words(), use_this_page());
    let details = page.details.read();
    let seasons = details.came().and_then(|details| details.seasons.as_ref());
    let named = seasons
        .into_iter()
        .flatten()
        .find(|info| info.season == season);
    let name = named.map_or_else(|| words.tr("Season").to_owned(), |info| info.name.clone());
    let current = page
        .history
        .read()
        .came()
        .and_then(|history| history.grades.get(&season).copied());
    rsx! {
        RatingDialog {
            title: fill(words.tr("Rate {name}"), &[("name", &name)]), current, onclose: move |()| page.close(),
            onsave: move |rating| page.run(page.rate_season(season, rating)),
        }
    }
}

/// "3. The Long Night": an episode in the title of a dialog.
fn numbered(episode: &Episode) -> String {
    format!("{}. {}", episode.episode, episode.name)
}

#[component]
fn RateEpisode(episode: Rc<Episode>) -> Element {
    let (words, page) = (use_words(), use_this_page());
    let current = page
        .watch_of(spot(&episode))
        .and_then(|watch| watch.rating)
        .filter(|&rating| rating > 0);
    rsx! {
        RatingDialog {
            title: fill(words.tr("Rate {name}"), &[("name", &numbered(&episode))]), current, onclose: move |()| page.close(),
            onsave: move |rating| page.run(page.rate_episode(episode.clone(), rating)),
        }
    }
}

#[component]
fn Grades(episode: Rc<Episode>) -> Element {
    let page = use_this_page();
    let Some(entry) = page.entry_id() else {
        return rsx! {};
    };
    let (season, number) = spot(&episode);
    rsx! { RatingHistory { entry, part: Part::Episode(season, number), onclose: move |()| page.close() } }
}

#[component]
fn Rewatches(episode: Option<Rc<Episode>>) -> Element {
    let page = use_this_page();
    let Some(entry) = page.entry_id() else {
        return rsx! {};
    };
    let part = episode.as_ref().map_or(Part::Whole, |episode| {
        Part::Episode(episode.season, episode.episode)
    });
    let title = match &episode {
        None => page.shown_name(),
        Some(episode) if page.only.peek().is_some() => episode.name.clone(),
        Some(episode) => numbered(episode),
    };
    rsx! {
        WatchEvents {
            entry, part, title, onchanged: move |summary| page.take(&summary), onclose: move |()| page.close(),
        }
    }
}

/// The picture as wide as the screen lets it be. A press anywhere closes it.
#[component]
fn Zoom(path: String) -> Element {
    let page = use_this_page();
    let words = use_words();
    rsx! {
        Dialog { title: page.shown_name(), onclose: move |()| page.close(),
            actions: rsx! {
                button { class: "text", r#type: "button", onclick: move |_| page.close(), {words.tr("Close")} }
            },
            img { class: "title-zoomed", src: "/{PICTURES}{path}", alt: "", onclick: move |_| page.close() }
        }
    }
}
