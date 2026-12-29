/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.397885
+ Revised: 	2026/12/29 21:51:38.546482
*/

//! Going to the next episode or the one before, by sliding a finger or a pen across the page. A mouse that is dragged
//! selects text, and so does a finger in a field.

use renar_platform_time::Instant;
use std::rc::Rc;

use dioxus::html::point_interaction::InteractionLocation;
use dioxus::prelude::*;
use renar_model_api::Episode;

use crate::page::{Answer, Job, Page, use_this_page, words};

/// Pixels a second from which a drag is a swipe.
const FAST: f64 = 200.0;
/// Pixels a finger may slip while it presses.
const SLIP: f64 = 24.0;

/// Which way to go.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Way {
    Next,
    Before,
}

/// The way a finger went that moved by `x` and `y` in `seconds`, if it was a swipe to one side.
fn way((x, y): (f64, f64), seconds: f64) -> Option<Way> {
    let is_swipe = x.abs() > SLIP && x.abs() > y.abs() && x.abs() >= FAST * seconds;
    is_swipe.then_some(if x < 0.0 { Way::Next } else { Way::Before })
}

/// Whether what `pointer` names goes from one episode to another when it slides.
fn slides(pointer: &str) -> bool {
    matches!(pointer, "touch" | "pen")
}

/// Whether a text field or a dialog is at `(x, y)`: sliding there is its own.
async fn is_in_a_field((x, y): (f64, f64)) -> bool {
    let own = "input, textarea, select, [contenteditable], .dialog";
    let look = format!(
        "const at = document.elementFromPoint({x}, {y}); return Boolean(at && at.closest('{own}'));"
    );
    let found = document::eval(&look).join::<bool>().await;
    found.unwrap_or_else(|error| {
        tracing::warn!(%error, "couldn't ask what was slid over");
        false
    })
}

/// What is beside an episode in its season.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Beside {
    Episode(i32),
    /// Nothing: the season ends, or begins, there.
    Edge,
}

/// What is beside `episode` in its season; `None` when the season doesn't have it.
fn beside(episodes: &[Rc<Episode>], episode: i32, way: Way) -> Option<Beside> {
    let at = episodes.iter().position(|other| other.episode == episode)?;
    let to = match way {
        Way::Next => Some(at + 1),
        Way::Before => at.checked_sub(1),
    };
    let other = to.and_then(|to| episodes.get(to));
    Some(other.map_or(Beside::Edge, |other| Beside::Episode(other.episode)))
}

/// The season beside `season`: of those `known` to the catalog, which may leave numbers out, or else the number beside it.
/// The specials are beside nothing.
fn season_beside(known: Option<&[i32]>, season: i32, way: Way) -> Option<i32> {
    let Some(known) = known else {
        let other = match way {
            Way::Next => season + 1,
            Way::Before => season - 1,
        };
        return (other > 0).then_some(other);
    };
    let known = known.iter().copied().filter(|number| *number > 0);
    match way {
        Way::Next => known.filter(|number| *number > season).min(),
        Way::Before => known.filter(|number| *number < season).max(),
    }
}

impl Page {
    async fn step(mut self, way: Way) {
        let Some((season, episode)) = *self.only.peek() else {
            return;
        };
        // while the season is on its way, or didn't come, nobody knows whether it ends here
        let here = self.episodes_of(season);
        match here.and_then(|episodes| beside(&episodes, episode, way)) {
            None => return,
            Some(Beside::Episode(number)) => return self.only.set(Some((season, number))),
            Some(Beside::Edge) => {}
        }
        let known = self.known_seasons().await;
        let Some(other) = season_beside(known.as_deref(), season, way) else {
            return self.say(words().tr("No more episodes"));
        };
        if self.episodes_of(other).is_some() {
            self.run(self.load_season(other)); // again if it may have changed, without keeping the reader waiting
        } else {
            self.fetch_season(other).await;
        }
        let answer = self.seasons.peek().get(&other).cloned();
        let number = answer
            .as_ref()
            .and_then(Answer::came)
            .and_then(|episodes| match way {
                Way::Next => episodes.first().map(|episode| episode.episode),
                Way::Before => episodes.last().map(|episode| episode.episode),
            });
        match (number, answer) {
            (Some(number), _) => {
                self.season.set(Some(other));
                self.only.set(Some((other, number)));
            }
            (None, Some(Answer::Failed)) => self.warn(words().tr("Could not load episodes")),
            // the session ended, which leads to signing in
            (None, None | Some(Answer::Waiting)) => {}
            (None, Some(_)) => self.say(words().tr("No more episodes")),
        }
    }
}

/// The page that is swiped. A list that is itself moved sideways keeps its drags to itself.
#[component]
pub fn Swiped(children: Element) -> Element {
    let page = use_this_page();
    let mut from = use_signal(|| None::<((f64, f64), Instant)>);
    let place = |event: &Event<PointerData>| {
        let at = event.client_coordinates();
        (at.x, at.y)
    };
    rsx! {
        div { class: "page title-swiped",
            onpointerdown: move |event| {
                let slides = slides(&event.pointer_type());
                from.set(slides.then(|| (place(&event), Instant::now())));
            },
            onpointercancel: move |_| from.set(None),
            onpointerup: move |event| {
                let Some((start, since)) = from.take() else { return };
                let end = place(&event);
                let moved = (end.0 - start.0, end.1 - start.1);
                if let Some(way) = way(moved, since.elapsed().as_secs_f64()) {
                    page.once(Job::Step, async move {
                        if !is_in_a_field(start).await {
                            page.step(way).await;
                        }
                    });
                }
            },
            {children}
        }
    }
}

#[cfg(test)]
mod tests;
