/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.693160
+ Revised: 	2026/12/28 07:30:17.933716
*/

//! Rows of people and of linked titles.

use dioxus::prelude::*;
use renar_model_api::{Adaptation, AdaptationMatch, Cast, Credits, GuestStar};
use renar_ui_shared::{Nav, Opening, Picture, Screen, Symbol, symbol_of, use_words};

use crate::page::use_this_page;

/// The catalog's word for a series' makers.
const CREATOR: &str = "Created by";

/// Somebody in a row: a photo, a name, and what they did.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Someone {
    pub name: String,
    pub photo: Option<String>,
    pub role: String,
}

impl From<&Cast> for Someone {
    fn from(actor: &Cast) -> Self {
        Self {
            name: actor.name.clone(),
            photo: actor.profile_url.clone(),
            role: actor.character.clone(),
        }
    }
}

impl From<&GuestStar> for Someone {
    fn from(guest: &GuestStar) -> Self {
        Self {
            name: guest.name.clone(),
            photo: guest.profile_url.clone(),
            role: guest.character.clone(),
        }
    }
}

/// The people, side by side. One without a photo has their first letter.
#[component]
pub fn People(people: Vec<Someone>) -> Element {
    let people = people
        .into_iter()
        .filter(|someone| !someone.name.is_empty());
    rsx! {
        div { class: "people sideways",
            // a finger here moves the row, not the page
            onpointerdown: move |event| event.stop_propagation(),
            for (at , someone) in people.enumerate() {
                div { key: "{at}", class: "person",
                    div { class: "face",
                        if someone.photo.is_some() {
                            Picture { path: someone.photo, fallback: Symbol::Person }
                        } else {
                            span { class: "title-letter", {someone.name.chars().take(1).collect::<String>()} }
                        }
                    }
                    span { class: "title-two-lines", dir: "auto", {someone.name.clone()} }
                    if !someone.role.is_empty() {
                        small { dir: "auto", {someone.role} }
                    }
                }
            }
        }
    }
}

/// Who made the title and who is in it.
#[component]
pub fn CastAndCrew() -> Element {
    let words = use_words();
    let page = use_this_page();
    let Credits {
        cast,
        directors,
        director_role,
        ..
    } = page.credits.read().clone();
    if cast.is_empty() && directors.is_empty() {
        return rsx! {};
    }
    let role = if director_role == CREATOR {
        words.tr("Creator")
    } else {
        words.tr("Director")
    };
    let makers = directors.into_iter().map(|person| Someone {
        name: person.name,
        photo: person.profile_url,
        role: role.to_owned(),
    });
    let people: Vec<_> = makers.chain(cast.iter().map(Someone::from)).collect();
    rsx! {
        h2 { {words.tr("Cast & crew")} }
        People { people }
    }
}

/// The books a film or series comes from; nothing when there are none.
#[component]
pub fn BasedOn() -> Element {
    let words = use_words();
    let links = use_this_page().links.read().clone();
    rsx! {
        if !links.is_empty() {
            h2 { {words.tr("Based on the book")} }
            LinkedTitles { links }
        }
    }
}

/// Cards of linked titles, each of which opens its own page.
#[component]
pub fn LinkedTitles(links: Vec<Adaptation>) -> Element {
    rsx! {
        div { class: "title-links sideways",
            for link in links {
                Linked { key: "{link.id}", link }
            }
        }
    }
}

#[component]
fn Linked(link: Adaptation) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let fit = match link.fit {
        AdaptationMatch::Direct | AdaptationMatch::Unknown => None,
        AdaptationMatch::Part => Some(words.tr("Based on part of this book")),
        AdaptationMatch::Whole => Some(words.tr("Based on the full work")),
    };
    let opening = Opening {
        kind: link.kind.into(),
        title_id: Some(link.id),
        name: link.title.clone(),
        poster: link.poster_url.clone(),
        entry: None,
        isbn: None,
    };
    rsx! {
        button { class: "title-link", r#type: "button",
            onclick: move |_| nav.go(Screen::Title(Box::new(opening.clone()))),
            div { class: "title-link-poster", Picture { path: link.poster_url.clone(), fallback: symbol_of(link.kind.into()) } }
            span { class: "title-two-lines", dir: "auto", {link.title.clone()} }
            if let Some(year) = link.year {
                small { "{year}" }
            }
            if let Some(fit) = fit {
                small { {fit} }
            }
            if link.in_library {
                small { class: "title-own", {words.tr("In your library")} }
            }
        }
    }
}
