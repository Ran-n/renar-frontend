/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.243856
+ Revised: 	2026/12/25 02:50:44.243856
*/

//! Ratings from 1 to 100: the reader's own on a button, given in a dialog, and the scores others give.

mod badge;
mod dialog;
mod gauge;
mod history;
mod loading;
mod newest;
mod scale;
mod store;

use dioxus::prelude::*;
use renar_model_api::Entry;
use renar_model_i18n::fill;
use renar_platform_api::{EpisodeRef, Thread, TitleRef};
use renar_ui_shared::{Words, use_changes, use_words};
use renar_ui_watch::HoldButton;

pub use badge::RatingArc;
pub use dialog::RatingDialog;
pub(crate) use gauge::{Gauge, use_grade};
pub use history::RatingHistory;
pub(crate) use newest::newest_rating;

use crate::identity::identity;
use badge::{Score, Source};
use scale::shown;
use store::{Rated, use_rated};

/// What `title`, or one of its episodes, is rated. The reader's own rating is there once it is in their library as
/// `entry`, and an episode's once they have watched it. Of `episode` only the numbers are read.
#[component]
pub fn Ratings(title: TitleRef, entry: Option<Entry>, episode: Option<EpisodeRef>) -> Element {
    let episode = episode.map(|episode| (episode.season, episode.episode));
    let of = Thread { title, episode };
    // another title or episode has its own, built afresh: only a list tells its rows apart by key
    rsx! {
        for of in [of] {
            Section { key: "{identity(&of)}", of, entry: entry.clone() }
        }
    }
}

#[component]
fn Section(of: Thread, entry: Option<Entry>) -> Element {
    let is_title = of.episode.is_none();
    let id = entry.as_ref().map(|entry| entry.id);
    let own = entry
        .as_ref()
        .and_then(|entry| entry.rating)
        .filter(|_| is_title);
    let rated = use_rated(&of, own);
    use_effect(use_reactive((&id,), move |(id,)| rated.take_entry(id)));
    use_effect(use_reactive((&own,), move |(own,)| {
        if is_title {
            rated.take_own(own);
        }
    }));
    use_changes(move |change| rated.hear(&change));
    let has_own = rated.entry.read().is_some() && (is_title || rated.again.read().is_some());
    let name = entry.map_or(of.title.name, |entry| entry.display_title);
    rsx! {
        div { class: "talk-ratings",
            if has_own {
                Own { rated, name }
            }
            Outside { rated }
        }
    }
}

/// The reader's own rating: a press gives one, and holding it down opens one for each time it was watched.
#[component]
fn Own(rated: Rated, name: String) -> Element {
    let words = use_words();
    let mut rating = use_signal(|| false);
    let mut history = use_signal(|| false);
    let own = rated.own.read().filter(|&own| own != 0).map(shown);
    let (label, caption) = own.map_or_else(
        || (words.tr("Rate").to_owned(), words.tr("Rate").to_owned()),
        |own| {
            let own = own.to_string();
            (
                fill(words.tr("Your rating: {rating}/100"), &[("rating", &own)]),
                own,
            )
        },
    );
    let name = rated.episode.read().clone().unwrap_or(name);
    let was_again = rated.again.read().is_some_and(|again| again > 0);
    let hold = use_callback(move |()| history.set(true));
    rsx! {
        HoldButton {
            class: "talk-own", label, onclick: move |()| rating.set(true), onhold: was_again.then_some(hold),
            RatingArc { rating: own }
            small { {caption} }
        }
        if rating() {
            RatingDialog {
                title: fill(words.tr("Rate {name}"), &[("name", &name)]), current: own,
                onsave: move |own| rated.rate(own), onclose: move |()| rating.set(false),
            }
        }
        if history() {
            if let Some(entry) = *rated.entry.read() {
                RatingHistory { entry, part: rated.part(), onclose: move |()| history.set(false) }
            }
        }
    }
}

/// How many gave Renar's score.
fn counted(count: i32, words: Words) -> Option<String> {
    match count {
        0 => None,
        1 => Some(words.tr("1 rating").to_owned()),
        _ => Some(fill(
            words.tr("{count} ratings"),
            &[("count", &count.to_string())],
        )),
    }
}

/// What the others give it, all together first.
#[component]
fn Outside(rated: Rated) -> Element {
    let words = use_words();
    let scores = use_memo(move || rated.scores());
    let scores = scores();
    rsx! {
        div { class: "talk-scores",
            if let Some(value) = scores.overall() {
                Score { source: Source::Overall, value }
            }
            if let Some((value, count)) = scores.renar {
                Score { source: Source::Renar, value, hint: counted(count, words) }
            }
            if let Some((value, _)) = scores.tmdb {
                Score { source: Source::Tmdb, value }
            }
        }
    }
}
