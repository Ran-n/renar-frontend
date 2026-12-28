/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.397885
+ Revised: 	2026/12/28 05:51:23.869282
*/

//! Going to the next episode or the one before, by sliding a finger or a pen across the page. A mouse that is dragged
//! selects text, and so does a finger in a field.

use std::rc::Rc;
use std::time::Instant;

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

/// The number beside `episode` in its season; `None` at the season's end.
fn beside(episodes: &[Rc<Episode>], episode: i32, way: Way) -> Option<i32> {
    let at = episodes.iter().position(|other| other.episode == episode)?;
    let to = match way {
        Way::Next => at + 1,
        Way::Before => at.checked_sub(1)?,
    };
    episodes.get(to).map(|episode| episode.episode)
}

impl Page {
    async fn step(mut self, way: Way) {
        let Some((season, episode)) = *self.only.peek() else {
            return;
        };
        let here = self.episodes_of(season);
        if let Some(number) = here.and_then(|episodes| beside(&episodes, episode, way)) {
            self.only.set(Some((season, number)));
            return;
        }
        let other = match way {
            Way::Next => season + 1,
            Way::Before => season - 1,
        };
        if other < 1 {
            self.say(words().tr("No more episodes"));
            return;
        }
        if self.episodes_of(other).is_none() {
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
            (None, Some(_)) => self.say(words().tr("No more episodes")),
            (None, None) => {} // the session ended, which leads to signing in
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
mod tests {
    use std::rc::Rc;

    use renar_model_api::Episode;

    use super::{Way, beside, slides, way};

    #[test]
    fn a_mouse_selects_text_and_goes_nowhere() {
        assert!(slides("touch") && slides("pen"));
        assert!(!slides("mouse") && !slides(""));
    }

    #[test]
    fn a_fast_drag_to_the_left_goes_on_and_to_the_right_goes_back() {
        assert_eq!(way((-120.0, 10.0), 0.2), Some(Way::Next));
        assert_eq!(way((120.0, -10.0), 0.2), Some(Way::Before));
    }

    #[test]
    fn a_slow_a_steep_or_a_tiny_drag_goes_nowhere() {
        for (moved, seconds) in [
            ((-120.0, 0.0), 1.0),
            ((-120.0, 200.0), 0.1),
            ((-10.0, 0.0), 0.01),
        ] {
            assert_eq!(way(moved, seconds), None, "{moved:?} in {seconds}");
        }
    }

    #[test]
    fn the_episode_beside_follows_the_list_and_not_the_numbers() {
        let season = [1, 2, 4].map(|episode| {
            Rc::new(Episode {
                episode,
                ..Episode::default()
            })
        });
        assert_eq!(beside(&season, 2, Way::Next), Some(4));
        assert_eq!(beside(&season, 4, Way::Before), Some(2));
        assert_eq!(beside(&season, 4, Way::Next), None);
        assert_eq!(beside(&season, 1, Way::Before), None);
        assert_eq!(beside(&season, 9, Way::Next), None);
    }
}
