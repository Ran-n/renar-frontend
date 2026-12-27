/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:29.898300
+ Revised: 	2026/12/25 02:50:29.898300
*/

//! The reader's choices on both settings, and their saves. They are the app's, not a screen's: a choice made just
//! before leaving still reaches the server, and coming back meanwhile finds it.

use dioxus::core::{ScopeId, provide_root_context, try_consume_context};
use dioxus::prelude::*;
use renar_model_api::{PremiumStyle, ProfileUpdate, User};
use renar_platform_api::{Api, ApiError};
use renar_ui_shared::{Account, Toasts, Words};

use crate::episode_label::EpisodeStyle;
use crate::newest::Newest;
use crate::progress::ProgressStyle;
use crate::session::{completed, is_over, note_saved, spawn_in_app};

/// A reader's own colour; `None` for the theme's.
pub type Colour = Option<String>;

/// Which of the two colours.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Figure {
    /// The season's.
    Season,
    /// The whole series'.
    Series,
}

/// Every choice of the two screens.
#[derive(Clone, Copy, PartialEq)]
pub struct Choices {
    /// How progress is drawn.
    pub style: Signal<Newest<ProgressStyle>>,
    /// The season's colour.
    pub season: Signal<Newest<Colour>>,
    /// The whole series' colour.
    pub series: Signal<Newest<Colour>>,
    /// How episodes are written.
    pub label: Signal<Newest<EpisodeStyle>>,
    /// The style being looked at; `None` for the saved one.
    pub looked_at: Signal<Option<ProgressStyle>>,
    /// The account as the last save here answered it: the choices know it already.
    own: Signal<Option<User>>,
}

fn kept<T: 'static>(value: T) -> Signal<T> {
    Signal::new_in_scope(value, ScopeId::ROOT)
}

/// The choices, following the account.
pub fn use_choices() -> Choices {
    let account = use_context::<Account>();
    let choices = use_hook(|| {
        let mut choices =
            try_consume_context().unwrap_or_else(|| provide_root_context(Choices::new()));
        choices.looked_at.set(None);
        if let Some(user) = account.now() {
            choices.follow(&user);
        }
        choices
    });
    use_effect(move || {
        if let Some(user) = account.user() {
            choices.follow(&user);
        }
    });
    choices
}

/// The answer to one save, and whether it was for the newest choice.
struct Outcome {
    answer: Result<User, ApiError>,
    newest: bool,
}

impl Choices {
    fn new() -> Self {
        Self {
            style: kept(Newest::default()),
            season: kept(Newest::default()),
            series: kept(Newest::default()),
            label: kept(Newest::default()),
            looked_at: kept(None),
            own: kept(None),
        }
    }

    /// Takes what the account holds, changed on another device or just loaded.
    fn follow(mut self, user: &User) {
        if self.own.peek().as_ref() == Some(user) {
            return;
        }
        let own = |colour: &Colour| colour.clone().filter(|_| user.is_premium);
        let before = *self.style.peek().confirmed();
        self.style.write().reset_to(ProgressStyle::of(user));
        self.season.write().reset_to(own(&user.home_season_color));
        self.series.write().reset_to(own(&user.home_series_color));
        self.label.write().reset_to(EpisodeStyle::of(user));
        if *self.style.peek().confirmed() != before {
            self.looked_at.set(None);
        }
    }

    /// Makes `style` the account's.
    pub fn pick_style(mut self, style: ProgressStyle) {
        self.looked_at.set(Some(style));
        let send = |api: Api, style: ProgressStyle| async move {
            let change = ProfileUpdate {
                home_progress_style: Some(style.wire().to_owned()),
                ..ProfileUpdate::default()
            };
            api.update_profile(&change).await
        };
        save(self.style, style, send, move |outcome| {
            if outcome.newest {
                self.looked_at.set(None); // the saved one shows, or the one from before when it failed
            }
            self.settle(outcome);
        });
    }

    /// Makes `label` the account's.
    pub fn pick_label(self, label: EpisodeStyle) {
        let send = |api: Api, label: EpisodeStyle| async move {
            let change = ProfileUpdate {
                episode_label_style: Some(label.wire().to_owned()),
                ..ProfileUpdate::default()
            };
            api.update_profile(&change).await
        };
        save(self.label, label, send, move |outcome| self.settle(outcome));
    }

    /// Makes `colour` the account's for `figure`. It shows at once.
    pub fn pick_colour(self, figure: Figure, colour: Colour) {
        let send = move |api: Api, colour: Colour| async move {
            let mut change = PremiumStyle::default();
            match figure {
                Figure::Season => change.home_season_color = Some(colour),
                Figure::Series => change.home_series_color = Some(colour),
            }
            api.update_premium_style(&change).await
        };
        let choice = match figure {
            Figure::Season => self.season,
            Figure::Series => self.series,
        };
        save(choice, colour, send, move |outcome| self.settle(outcome));
    }

    fn settle(mut self, outcome: Outcome) {
        match outcome.answer {
            Ok(saved) if outcome.newest => {
                let user = completed(saved, consume_context::<Account>().now().as_ref());
                self.own.set(Some(user.clone()));
                note_saved(user);
            }
            Ok(_) => {}
            Err(error) if is_over(&error) => {}
            Err(error) => {
                let words = consume_context::<Words>();
                consume_context::<Toasts>().complain(words.error(&error));
            }
        }
    }
}

/// Sends `value`, and after its answer whatever was chosen meanwhile, telling `heard` about each answer.
fn save<T, F>(
    mut choice: Signal<Newest<T>>,
    value: T,
    send: impl Fn(Api, T) -> F + 'static,
    mut heard: impl FnMut(Outcome) + 'static,
) where
    T: Clone + PartialEq + 'static,
    F: Future<Output = Result<User, ApiError>> + 'static,
{
    let mut next = choice.write().choose(value);
    if next.is_none() {
        return;
    }
    spawn_in_app(async move {
        let api = consume_context::<Api>();
        while let Some(sent) = next {
            let answer = send(api.clone(), sent.value.clone()).await;
            let known = choice.write().answered(&sent, &answer);
            heard(Outcome {
                answer,
                newest: known.newest,
            });
            next = known.next;
        }
    });
}
