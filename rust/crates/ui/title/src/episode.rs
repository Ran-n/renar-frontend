/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.322251
+ Revised: 	2026/12/28 07:30:17.697725
*/

//! One episode's page: its picture, what the reader did with it, what it tells, its guests, and what others say.

mod own;
mod steps;

use std::rc::Rc;

use dioxus::prelude::*;
use renar_model_api::{Episode, GuestStar};
use renar_platform_api::EpisodeRef;
use renar_ui_home::episode_label::EpisodeStyle;
use renar_ui_shared::{
    Account, IconButton, Loading, Nav, Opening, Picture, Screen, Symbol, use_words,
};
use renar_ui_talk::{Comments, Failure, Ratings};

use crate::asks::{Ask, Asked};
use crate::banner::EditPicture;
use crate::bar::BarName;
use crate::episodes::AirLine;
use crate::history::Spot;
use crate::page::{Answer, Page, use_page, use_this_page};
use crate::people::{People, Someone};
use crate::pictures::Frame;
use own::Own;
use steps::Swiped;

/// The page of an episode of the series `title`. Sliding a finger to the left goes to the next one, and to the right to
/// the one before.
#[component]
pub fn EpisodeScreen(title: Opening, season: i32, episode: i32) -> Element {
    let page = use_page(&title, Some((season, episode)));
    use_hook(|| page.load_episode());
    let only = (page.only)().unwrap_or((season, episode));
    rsx! {
        div { class: "screen",
            Bar { spot: only }
            // each episode has its own, built afresh and from its top
            for spot in [only] {
                Swiped { key: "{spot.0}-{spot.1}", Body { spot } }
            }
        }
        Asked {}
    }
}

/// How the reader has episodes numbered; the other ways are premium's.
fn use_label((season, episode): Spot) -> String {
    let words = use_words();
    let user = use_context::<Account>().user();
    let style = user.as_ref().map(EpisodeStyle::of).unwrap_or_default();
    style.write(season, episode, words.lang())
}

#[component]
fn Bar(spot: Spot) -> Element {
    let nav = use_context::<Nav>();
    let page = use_this_page();
    let label = use_label(spot);
    let name = format!("{} · {label}", page.shown_name());
    let share = move |_: MouseEvent| {
        // nothing to share until the episode is there
        if let Answer::Came(episode) = found(&page, spot) {
            page.share_episode(episode, label.clone());
        }
    };
    let has_series = page.reference().id.is_some();
    rsx! {
        header { class: "bar",
            IconButton { symbol: Symbol::Back, label: "Back", onclick: move |_| nav.back() }
            button { class: "title-series", r#type: "button", disabled: !has_series,
                onclick: move |_| nav.go(Screen::Title(Box::new(page.as_opening()))),
                BarName { name }
            }
            IconButton { symbol: Symbol::Share, label: "Share", onclick: share }
        }
    }
}

/// The episode at `spot`, among those of its season.
fn found(page: &Page, (season, episode): Spot) -> Answer<Rc<Episode>> {
    let seasons = page.seasons.read();
    match seasons.get(&season) {
        None | Some(Answer::Waiting) => Answer::Waiting,
        Some(Answer::Failed | Answer::Nothing) => Answer::Failed,
        Some(Answer::Came(episodes)) => {
            let found = episodes.iter().find(|other| other.episode == episode);
            found.cloned().map_or(Answer::Nothing, Answer::Came)
        }
    }
}

#[component]
fn Body(spot: Spot) -> Element {
    let words = use_words();
    let page = use_this_page();
    let answer = use_memo(move || found(&page, spot));
    match answer() {
        Answer::Waiting => rsx! { Loading {} },
        Answer::Failed => rsx! {
            Failure { text: words.tr("Could not load this episode"), onretry: move |()| page.load_episode() }
        },
        Answer::Nothing => {
            rsx! { p { class: "title-danger", role: "alert", {words.tr("Episode not found")} } }
        }
        Answer::Came(episode) => rsx! { Whole { episode } },
    }
}

#[component]
fn Whole(episode: Rc<Episode>) -> Element {
    let words = use_words();
    let page = use_this_page();
    let title = page.reference();
    let of = title.id.unwrap_or_default();
    let place = EpisodeRef {
        of,
        season: episode.season,
        episode: episode.episode,
    };
    rsx! {
        Still { episode: episode.clone() }
        Own { episode: episode.clone() }
        Ratings { title: title.clone(), entry: page.entry.read().clone(), episode: place }
        if !episode.overview.is_empty() {
            h2 { {words.tr("Overview")} }
            p { class: "title-text", dir: "auto", {episode.overview.clone()} }
        }
        Guests { guests: episode.guest_stars.clone() }
        h2 { {words.tr("Comments")} }
        Comments { title, episode: place }
    }
}

#[component]
fn Guests(guests: Vec<GuestStar>) -> Element {
    let words = use_words();
    if guests.is_empty() {
        return rsx! {};
    }
    let people: Vec<_> = guests.iter().map(Someone::from).collect();
    rsx! {
        h2 { {words.tr("Guest cast")} }
        People { people }
    }
}

/// The episode's picture with its name and day over it. Without one only the reader's own series keep its place, to add
/// one there.
#[component]
fn Still(episode: Rc<Episode>) -> Element {
    let page = use_this_page();
    let spot = (episode.season, episode.episode);
    let own = page
        .history
        .read()
        .came()
        .and_then(|history| history.still(spot).map(|still| still.still_url.clone()));
    let still = own.or_else(|| episode.still_url.clone());
    let owned = page.entry.read().is_some();
    let name = rsx! {
        h2 { class: "title-name", dir: "auto", {episode.name.clone()} }
        AirLine { day: episode.air_date.clone() }
    };
    if still.is_none() && !owned {
        return rsx! { div { class: "title-plain", {name} } };
    }
    let class = if still.is_some() {
        "banner"
    } else {
        "banner title-bare"
    };
    rsx! {
        div { class,
            if let Some(still) = still {
                StillPicture { still, name: episode.name.clone() }
            }
            div { class: "front", div { {name} } }
            if owned {
                EditPicture { label: "Change episode still", frame: Frame::Still(spot) }
            }
        }
    }
}

#[component]
fn StillPicture(still: String, name: String) -> Element {
    let page = use_this_page();
    rsx! {
        Picture { path: still.clone(), fallback: Symbol::Film }
        button { class: "shade title-zoom", r#type: "button", aria_label: name,
            onclick: move |_| page.open(Ask::Zoom(still.clone())),
        }
    }
}
