/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.243856
+ Revised: 	2026/12/28 12:03:42.527092
*/

//! Ratings from 1 to 100: the reader's own on a button, given in a dialog, and the scores others give.

mod badge;
mod dialog;
mod gauge;
mod given;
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
pub(crate) use gauge::{Gauge, number_of, use_grade_from};
pub use given::{Given, Mine};
pub use history::RatingHistory;
pub(crate) use newest::newest_rating;
#[cfg(test)]
pub(crate) use newest::tell;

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
    use_effect(use_reactive((&id, &own), move |(id, own)| {
        rated.take_entry(id, own);
    }));
    use_changes(move |change| rated.hear(&change));
    let has_own = rated.entry.read().is_some() && (is_title || rated.again.read().is_some());
    let name = entry.map_or(of.title.name, |entry| entry.display_title);
    rsx! {
        div { class: "talk-ratings sideways",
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
    let caption = own.map_or_else(|| words.tr("Rate").to_owned(), |own| own.to_string());
    let name = rated.episode.read().clone().unwrap_or(name);
    let again = rated.again.read().unwrap_or(0);
    let hold = use_callback(move |()| history.set(true));
    rsx! {
        HoldButton {
            class: "talk-own", label: rating_label(own, again, words), onclick: move |()| rating.set(true),
            onhold: (again > 0).then_some(hold),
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

/// What the button of the reader's own `rating` is called. Something watched `again`
/// has one for each time, which holding it down opens.
#[must_use]
pub fn rating_label(rating: Option<i32>, again: i32, words: Words) -> String {
    let label = rating.map_or_else(
        || words.tr("Rate").to_owned(),
        |rating| {
            let rating = rating.to_string();
            fill(
                words.tr("Your rating: {rating}/100"),
                &[("rating", &rating)],
            )
        },
    );
    if again > 0 {
        let hold = words.tr("Long-press to see the rating history");
        return format!("{label} · {hold}");
    }
    label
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

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_ui_shared::Words;
    use renar_ui_shared::testing::use_app;

    use super::rating_label;

    #[test]
    fn the_button_says_what_holding_it_does_only_when_it_does_something() {
        fn app() -> Element {
            use_app();
            rsx! {}
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        dom.in_scope(ScopeId::APP, || {
            let label = |rating, again| rating_label(rating, again, consume_context::<Words>());
            assert_eq!(label(None, 0), "Rate");
            assert_eq!(label(Some(80), 0), "Your rating: 80/100");
            assert!(label(Some(80), 2).starts_with("Your rating: 80/100 · Long-press"));
        });
    }
}
