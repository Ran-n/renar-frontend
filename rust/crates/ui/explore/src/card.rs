/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.532645
+ Revised: 	2026/12/28 07:30:13.018607
*/

//! One title: its poster, its name on up to two lines, and a foot with the year, the grade and the button that adds it
//! or takes it out. One in the library shows how far the reader is.

use dioxus::prelude::*;
use renar_model_api::{Found, Kind};
use renar_platform_api::{PictureSize, sized};
use renar_ui_shared::{
    AskToRemove, IconButton, IdleIcon, Nav, Opening, Picture, PosterProgress, Screen, Symbol,
    symbol_of,
};

use crate::grade::Grade;
use crate::owned::Mark;
use crate::store::{Explore, Leaving};

/// A column is up to 160 px wide, 360 to 480 real ones on a phone.
const POSTER: PictureSize = PictureSize("w342");
/// Book covers come 180 px wide or large, and nothing between: this asks for the large one.
const COVER: PictureSize = PictureSize("w500");

/// The card of `found`. A press on it opens the title; one on the button adds it, or asks to take it out.
#[component]
pub fn TitleCard(found: Found) -> Element {
    let nav = use_context::<Nav>();
    let kind = Kind::from(found.kind);
    let is_book = kind == Kind::Book;
    let size = if is_book { COVER } else { POSTER };
    let poster = found
        .poster_url
        .as_deref()
        .map(|path| sized(path, size).into_owned());
    // a book shows who wrote it where the others have only the year
    let author = found
        .authors
        .first()
        .filter(|_| is_book)
        .map(|author| author.name.clone());
    let opened = found.clone();
    rsx! {
        div { class: if is_book { "explore-card book" } else { "explore-card" },
            button { class: "explore-open", onclick: move |_| nav.go(Screen::Title(Box::new(opening(&opened)))),
                div { class: "explore-poster", Picture { path: poster, fallback: symbol_of(kind) } }
                b { dir: "auto", {found.title.clone()} }
                div { class: "explore-foot",
                    div { class: "explore-facts",
                        if let Some(author) = author { span { dir: "auto", {author} } }
                        if let Some(year) = found.year { span { "{year}" } }
                    }
                    Grade { title: found.id, catalog: found.vote_average, votes: found.vote_count }
                }
            }
            Bar { title: found.id, kind }
            LibraryButton { found }
        }
    }
}

fn opening(found: &Found) -> Opening {
    Opening {
        kind: Kind::from(found.kind),
        title_id: Some(found.id),
        name: found.title.clone(),
        poster: found.poster_url.clone(),
        entry: None,
        isbn: None,
    }
}

/// How far the reader is, at the foot of the poster of a title in their library.
#[component]
fn Bar(title: i64, kind: Kind) -> Element {
    let explore = use_context::<Explore>();
    let progress = use_memo(move || match explore.owned.mark(title) {
        Mark::Added(held) => held.progress,
        Mark::Unknown | Mark::Addable | Mark::Adding => None,
    });
    let Some(progress) = progress() else {
        return rsx! {};
    };
    rsx! {
        div { class: "explore-bar", PosterProgress { progress, kind } }
    }
}

/// Adds the title, or takes it out once the reader says so.
#[component]
fn LibraryButton(found: Found) -> Element {
    let mut explore = use_context::<Explore>();
    let id = found.id;
    let mark = use_memo(move || explore.owned.mark(id));
    rsx! {
        div { class: "explore-add",
            match mark() {
                Mark::Unknown => rsx! {},
                Mark::Addable => rsx! {
                    IconButton {
                        symbol: Symbol::AddCircle, label: "Add to library", of: found.title.clone(),
                        onclick: move |_| explore.owned.add(found.clone()),
                    }
                },
                Mark::Adding => rsx! { IdleIcon { symbol: Symbol::Hourglass, label: "Add to library", of: found.title.clone() } },
                Mark::Added(held) => match held.entry {
                    Some(entry) => rsx! {
                        IconButton {
                            symbol: Symbol::Tick, label: "Remove from library", of: found.title.clone(),
                            onclick: move |_| explore.removing.set(Some(Leaving {
                                entry, name: found.title.clone(), loses_marks: held.has_marks,
                            })),
                        }
                    },
                    None => rsx! { IdleIcon { symbol: Symbol::Tick, label: "Already in your library", of: found.title.clone() } },
                },
            }
        }
    }
}

/// The question before a title leaves the library. It is drawn over the whole screen: a card cuts what doesn't fit it.
#[component]
pub fn AskFirst() -> Element {
    let mut explore = use_context::<Explore>();
    let Some(leaving) = explore.removing.read().clone() else {
        return rsx! {};
    };
    let Leaving {
        entry,
        name,
        loses_marks,
    } = leaving;
    rsx! {
        AskToRemove {
            name, loses_marks, onclose: move |()| explore.removing.set(None),
            onremove: move |()| explore.owned.remove(entry),
        }
    }
}
