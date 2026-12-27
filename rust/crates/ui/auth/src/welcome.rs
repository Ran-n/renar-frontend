/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:09.645196
+ Revised: 	2026/12/25 15:42:57.058018
*/

//! The tour a new account sees once: seven steps, and after the first the page goes dark except for a round light over
//! the part of the app being introduced. The bars under the dark are copies, so a press on the lit part goes on with the
//! tour instead of leaving it.

mod bars;
mod shows;

use dioxus::prelude::*;
use renar_model_api::{ProfileUpdate, User};
use renar_platform_api::{Api, ApiError};
use renar_ui_shared::{Account, MARK, Nav, Screen, use_words};

use crate::account::ended;
use bars::{TabsCopy, TopCopy};
use shows::{STEPS, Shows};

/// The screen the app opens on for `user`, who chose between Home and the library.
#[must_use]
pub const fn landing(user: &User) -> Screen {
    if user.home_on_launch {
        Screen::Home
    } else {
        Screen::Library
    }
}

#[derive(Clone, Copy, PartialEq)]
struct Tour {
    step: Signal<usize>,
    busy: Signal<bool>,
}

impl Tour {
    fn next(mut self) {
        if *self.busy.peek() {
            return;
        }
        let step = *self.step.peek();
        if step + 1 < STEPS {
            self.step.set(step + 1);
        } else {
            self.finish();
        }
    }

    fn previous(mut self) {
        let step = *self.step.peek();
        self.step.set(step.saturating_sub(1));
    }

    /// Tells the account that it has seen the tour, and opens the app. A failure only means seeing it once more.
    fn finish(mut self) {
        if *self.busy.peek() {
            return;
        }
        self.busy.set(true);
        spawn(async move {
            let account = consume_context::<Account>();
            match say_seen().await {
                Ok(()) => {
                    account.note_save();
                    account.set(account.now().map(|user| User {
                        has_seen_welcome: true,
                        ..user
                    }));
                }
                Err(error) if ended(&error) => return,
                Err(error) => tracing::warn!(%error, "could not save that the tour was seen"),
            }
            let first = account.now().as_ref().map_or(Screen::Home, landing);
            consume_context::<Nav>().go(first);
        });
    }
}

async fn say_seen() -> Result<(), ApiError> {
    let change = ProfileUpdate {
        has_seen_welcome: Some(true),
        ..ProfileUpdate::default()
    };
    consume_context::<Api>()
        .update_profile(&change)
        .await
        .map(drop)
}

/// The tour. It ends on the screen the account starts on.
#[component]
pub fn WelcomeScreen() -> Element {
    let words = use_words();
    let tour = Tour {
        step: use_signal(|| 0),
        busy: use_signal(|| false),
    };
    let shows = Shows::at((tour.step)());
    rsx! {
        main { class: "auth-tour",
            if let Some(dark) = shows.dark() {
                TopCopy { tour, title: shows.bar_title(words) }
                TabsCopy { tour, open: if let Shows::Tab(tab) = shows { Some(tab) } else { None } }
                div { class: "auth-tour-dark", style: "background-image: {dark}" }
            }
            div { class: "auth-tour-words",
                div { class: "auth-tour-text", aria_live: "polite",
                    if shows == Shows::Greeting {
                        div { class: "auth-tour-mark", dangerous_inner_html: MARK }
                    }
                    h1 { {shows.title(words)} }
                    p { {shows.text(words)} }
                    p { class: "auth-tour-hint", {shows.hint(words)} }
                    Dots { step: tour.step }
                }
                Choices { tour }
            }
        }
    }
}

#[component]
fn Dots(step: Signal<usize>) -> Element {
    rsx! {
        div { class: "auth-tour-dots", aria_hidden: "true",
            for dot in 0..STEPS {
                i { key: "{dot}", class: if dot == step() { "on" } }
            }
        }
    }
}

#[component]
fn Choices(tour: Tour) -> Element {
    let words = use_words();
    let (step, busy) = ((tour.step)(), (tour.busy)());
    let is_last = step + 1 == STEPS;
    rsx! {
        div { class: "auth-tour-choices",
            if step > 0 {
                button { class: "auth-tour-plain", r#type: "button", disabled: busy, onclick: move |_| tour.previous(),
                    {words.tr("Previous")}
                }
            }
            if !is_last {
                button { class: "auth-tour-plain", r#type: "button", disabled: busy, onclick: move |_| tour.finish(),
                    {words.tr("Skip")}
                }
            }
            button { class: "auth-tour-next", r#type: "button", disabled: busy, aria_busy: busy,
                onclick: move |_| tour.next(),
                if busy {
                    span { class: "auth-tour-wait", dangerous_inner_html: MARK }
                } else if is_last {
                    {words.tr("Get Started")}
                } else {
                    {words.tr("Next")}
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::User;
    use renar_ui_shared::Screen;

    use super::landing;

    #[test]
    fn the_app_opens_where_the_reader_chose() {
        let mut user = User {
            home_on_launch: true,
            ..User::default()
        };
        assert_eq!(landing(&user), Screen::Home);
        user.home_on_launch = false;
        assert_eq!(landing(&user), Screen::Library);
    }
}
