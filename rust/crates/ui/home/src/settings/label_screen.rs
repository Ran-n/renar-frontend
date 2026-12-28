/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:29.974621
+ Revised: 	2026/12/28 05:51:19.371324
*/

//! How season and episode numbers are written: each way shown on a sample row.

use dioxus::prelude::*;
use renar_platform_api::{Api, ApiError};
use renar_ui_auth::Asked;
use renar_ui_shared::{Account, Icon, Nav, Screen, Symbol, use_words};

use super::choices::{Choices, use_choices};
use super::frame::{Crown, Frame, Stage};
use crate::episode_label::EpisodeStyle;
use crate::session::{is_over, take_over};

/// The sample's names, never translated.
const SHOW: &str = "Breaking Bad";
const EPISODE: &str = "Say My Name";

/// The setting's screen.
#[component]
pub fn EpisodeLabelStyleScreen() -> Element {
    let words = use_words();
    let account = use_context::<Account>();
    let choices = use_choices();
    let mut problem = use_signal(|| None::<ApiError>);
    let load = move || async move {
        problem.set(None);
        let asked = Asked::now();
        match consume_context::<Api>().me().await {
            Ok(user) => take_over(asked, &user),
            Err(error) if is_over(&error) => {}
            Err(error) => problem.set(Some(error)),
        }
    };
    use_future(load);
    let user = account.user();
    let has_premium = user.as_ref().is_some_and(|user| user.is_premium);
    let stage = match (problem(), user) {
        (Some(error), _) => Stage::Failed(error),
        (None, Some(_)) => Stage::Ready,
        (None, None) => Stage::Loading,
    };
    rsx! {
        Frame { title: words.tr("Episode label"), stage, onretry: move |()| { spawn(load()); },
            p { class: "home-about", {words.tr("Choose how season and episode numbers show up next to episode titles.")} }
            for style in EpisodeStyle::ALL {
                Way { key: "{style.wire()}", choices, style, is_locked: style.needs_premium() && !has_premium }
            }
        }
    }
}

/// One way to write them. A locked one leads to premium.
#[component]
fn Way(choices: Choices, style: EpisodeStyle, is_locked: bool) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let is_chosen = *choices.label.read().confirmed() == style;
    let sample = style.write(1, 5, words.lang());
    let needs = is_locked.then(|| words.tr("Requires Premium"));
    let class = match (is_chosen, is_locked) {
        (true, _) => "home-way chosen",
        (_, true) => "home-way locked",
        _ => "home-way",
    };
    rsx! {
        button { class, r#type: "button", aria_pressed: is_chosen, title: needs,
            onclick: move |_| if is_locked { nav.go(Screen::Premium) } else { choices.pick_label(style) },
            div { class: "home-way-name",
                strong { {words.tr(style.label())} }
                if is_locked {
                    Crown { size: 18 }
                } else {
                    Icon { symbol: if is_chosen { Symbol::Check } else { Symbol::Circle }, size: 20 }
                }
            }
            div { class: "home-sample",
                i {}
                div {
                    b { {SHOW} }
                    small { "{sample} · {EPISODE}" }
                }
            }
        }
    }
}
