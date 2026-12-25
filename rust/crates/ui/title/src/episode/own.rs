/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.362554
+ Revised: 	2026/12/25 02:50:46.362554
*/

//! What the reader did with the episode.

use std::rc::Rc;

use dioxus::prelude::*;
use renar_model_api::{Episode, WatchedEpisode};
use renar_platform_api::{Part, Watch};
use renar_ui_shared::use_words;
use renar_ui_talk::Failure;
use renar_ui_watch::{Moment, Place, WatchDate, WatchPlace};

use crate::check::{Check, Rewatch};
use crate::marks::spot;
use crate::page::{Answer, use_this_page};

/// The check, the rewatches, and when and where it was watched. Nothing for a series outside the library, and no
/// buttons until it is known what was watched: marking from a guess could wipe a grade.
#[component]
pub fn Own(episode: Rc<Episode>) -> Element {
    let words = use_words();
    let page = use_this_page();
    let at = spot(&episode);
    let problem = page.problem.read().as_ref().map(|error| words.error(error));
    let entry = page.entry.read().as_ref().map(|entry| entry.id);
    let history = page.history.read();
    let retry = move |()| page.load_episode();
    let Some(entry) = entry else {
        return rsx! {
            if let Some(text) = problem {
                Failure { text, onretry: retry }
            }
        };
    };
    match &*history {
        Answer::Waiting => rsx! { div { class: "title-waiting" } },
        Answer::Failed | Answer::Nothing => rsx! {
            Failure { text: words.tr("Could not load what you have watched"), onretry: retry }
        },
        Answer::Came(history) => {
            let watch = history.watched.get(&at).cloned();
            rsx! {
                div { class: "title-actions title-large",
                    Check { episode: episode.clone(), watch: watch.clone() }
                    if watch.is_some() {
                        Rewatch { episode, watch: watch.clone(), named: true }
                    }
                }
                if let Some(watch) = watch {
                    Watched { entry, watch }
                }
            }
        }
    }
}

/// When and where it was watched the first time.
#[component]
fn Watched(entry: i64, watch: WatchedEpisode) -> Element {
    let page = use_this_page();
    let of = Watch::Of(Part::Episode(watch.season, watch.episode));
    let when = watch.watched_at.map(|at| Moment {
        at,
        offset: watch.utc_offset_minutes,
    });
    let place = Place {
        screen: watch.screen,
        provider: watch.provider_id,
    };
    rsx! {
        div { class: "watch-line",
            WatchDate { entry, watch: of, when, onsaved: move |summary| page.take(&summary) }
            WatchPlace { entry, watch: of, place, onsaved: move |summary| page.take(&summary) }
        }
    }
}
