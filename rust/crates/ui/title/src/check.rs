/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.274636
+ Revised: 	2026/12/28 07:30:17.608248
*/

//! The check of an episode and the buttons beside it.

use std::rc::Rc;

use dioxus::prelude::*;
use renar_model_api::{Episode, WatchedEpisode};
use renar_model_i18n::fill;
use renar_ui_shared::{Icon, Symbol, Words, use_words};
use renar_ui_talk::{RatingArc, rating_label};
use renar_ui_watch::{HoldButton, Tally, air_text, is_future};

use crate::asks::Ask;
use crate::marks::spot;
use crate::page::{Job, use_this_page};
use crate::tracking::again_text;

fn again_of(watch: Option<&WatchedEpisode>) -> i32 {
    watch.map_or(0, |watch| watch.rewatch_count)
}

/// What pressing the check does.
fn check_text(episode: &Episode, watch: Option<&WatchedEpisode>, words: Words) -> String {
    let day = episode.air_date.as_deref();
    let text = match (watch, day) {
        (None, Some(day)) if is_future(Some(day)) => {
            return fill(
                words.tr("Airs on {date}"),
                &[("date", &air_text(day, words))],
            );
        }
        (None, _) => words.tr("Mark watched"),
        (Some(watch), _) if watch.rewatch_count > 0 => {
            words.tr("Tap to undo last rewatch · long-press to log another")
        }
        (Some(_), _) => words.tr("Tap to unmark · long-press to log a rewatch"),
    };
    text.to_owned()
}

/// What a screen reader calls an episode among the others of its season: "3. The Quiet Bell".
fn numbered(episode: &Episode) -> String {
    format!("{}. {}", episode.episode, episode.name)
}

/// Marks the episode or takes it back; held down, it counts a rewatch.
#[component]
pub fn Check(episode: Rc<Episode>, watch: Option<WatchedEpisode>) -> Element {
    let words = use_words();
    let page = use_this_page();
    let at = spot(&episode);
    let again = again_of(watch.as_ref());
    let label = check_text(&episode, watch.as_ref(), words);
    let disabled = watch.is_none() && is_future(episode.air_date.as_deref());
    let hold = use_callback(move |()| page.once(Job::Episode(at), page.watch_again(at)));
    let is_watched = watch.is_some();
    rsx! {
        HoldButton {
            label, of: numbered(&episode), class: if is_watched { "title-check on" } else { "title-check" }, disabled,
            onclick: move |()| page.once(Job::Episode(at), page.check(episode.clone())),
            onhold: is_watched.then_some(hold),
            Icon { symbol: if is_watched { Symbol::Check } else { Symbol::Circle } }
            if again > 0 {
                span { class: "title-again", "{again}" }
            }
        }
    }
}

/// Grades the episode; held down, it opens the grade of each time it was watched.
#[component]
pub fn Grade(episode: Rc<Episode>, watch: Option<WatchedEpisode>) -> Element {
    let words = use_words();
    let page = use_this_page();
    let rating = watch
        .as_ref()
        .and_then(|watch| watch.rating)
        .filter(|&rating| rating > 0);
    let again = again_of(watch.as_ref());
    let of = episode.clone();
    let hold = use_callback(move |()| page.open(Ask::Grades(of.clone())));
    rsx! {
        HoldButton {
            label: rating_label(rating, again, words), of: numbered(&episode), class: "title-mark", disabled: watch.is_none(),
            onclick: move |()| page.open(Ask::RateEpisode(episode.clone())),
            onhold: (again > 0).then_some(hold),
            RatingArc { rating }
        }
    }
}

/// Counts a rewatch of the episode; held down, it opens the ones there are. `named` writes how many under it.
#[component]
pub fn Rewatch(
    episode: Rc<Episode>,
    watch: Option<WatchedEpisode>,
    #[props(default)] named: bool,
) -> Element {
    let words = use_words();
    let page = use_this_page();
    let at = spot(&episode);
    let again = again_of(watch.as_ref());
    let label = if watch.is_some() {
        words.tr("Tap to log a rewatch · long-press to see/remove past rewatches")
    } else {
        words.tr("Watch this episode before rewatching it")
    };
    rsx! {
        HoldButton {
            label, of: numbered(&episode), class: if named { "title-labelled" } else { "title-mark" }, disabled: watch.is_none(),
            onclick: move |()| page.once(Job::Episode(at), page.watch_again(at)),
            onhold: move |()| page.open(Ask::Rewatches(Some(episode.clone()))),
            Tally { count: again }
            if named {
                small { {again_text(again, words)} }
            }
        }
    }
}
