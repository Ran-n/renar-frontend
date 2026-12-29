/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:30.092322
+ Revised: 	2026/12/29 16:29:19.571026
*/

//! How progress is drawn on Home, and in which colours: a preview of Home's own two cards follows every choice.

use dioxus::prelude::*;
use futures_util::future::join;
use renar_model_api::Kind;
use renar_platform_api::{Api, ApiError};
use renar_ui_auth::Asked;
use renar_ui_shared::{Account, Icon, Loading, Nav, Screen, Symbol, Theme, use_words};

use super::choices::{Choices, Figure, use_choices};
use super::frame::{Frame, Stage};
use super::picker::ColourPicker;
use super::style_chips::StyleChips;
use crate::colours::ProgressColours;
use crate::hero::{Face, Hero};
use crate::progress::ProgressStyle;
use crate::row::Row;
use crate::session::{is_over, take_over};

/// The sample's figures: neither bar looks empty or full.
const SEASON: f64 = 0.5;
const SERIES: f64 = 0.32;

/// The colours premium offers, or why they didn't come.
type Palette = Option<Result<Vec<String>, ApiError>>;

/// The account, fresh, and the palette, asked for at once when the reader is known to have premium.
async fn load() -> Result<Vec<String>, ApiError> {
    let (api, account) = (consume_context::<Api>(), consume_context::<Account>());
    let asked = Asked::now();
    let expected = account.now().is_some_and(|user| user.is_premium);
    let (user, palette) = if expected {
        let (user, palette) = join(api.me(), api.premium_palette()).await;
        (user?, Some(palette))
    } else {
        (api.me().await?, None)
    };
    let has_premium = user.is_premium;
    take_over(asked, &user);
    match palette {
        _ if !has_premium => Ok(Vec::new()),
        Some(palette) => palette,
        None => api.premium_palette().await,
    }
}

/// The setting's screen.
#[component]
pub fn HomeProgressStyleScreen() -> Element {
    let words = use_words();
    let account = use_context::<Account>();
    let choices = use_choices();
    let mut palette = use_signal(|| Palette::None);
    let reload = move || async move {
        palette.set(None);
        match load().await {
            Err(error) if is_over(&error) => {}
            answer => palette.set(Some(answer)),
        }
    };
    use_future(reload);
    let user = account.user();
    let has_premium = user.as_ref().is_some_and(|user| user.is_premium);
    let stage = match (&*palette.read(), user) {
        (Some(Err(error)), _) => Stage::Failed(error.clone()),
        (_, Some(_)) => Stage::Ready,
        (_, None) => Stage::Loading,
    };
    let colours = palette
        .read()
        .as_ref()
        .and_then(|answer| answer.clone().ok());
    rsx! {
        Frame { title: words.tr("Home progress style"), stage, onretry: move |()| { spawn(reload()); },
            p { class: "home-about", {words.tr("Choose how season and series progress show up on Home.")} }
            StyleChips { choices, has_premium }
            Preview { choices }
            section { class: "home-colours",
                h2 { {words.tr("Colors").to_uppercase()} }
                if !has_premium {
                    NeedsPremium {}
                } else if let Some(palette) = colours {
                    Pickers { choices, palette }
                } else {
                    Loading {}
                }
            }
        }
    }
}

/// Home's two cards with sample shows, which do nothing.
#[component]
fn Preview(choices: Choices) -> Element {
    let theme = use_context::<Signal<Theme>>();
    let look = use_memo(move || theme.read().look());
    let colours = use_memo(move || {
        let (season, series) = (choices.season.read(), choices.series.read());
        ProgressColours::new(
            &look.read(),
            season.value().as_deref(),
            series.value().as_deref(),
        )
    });
    let style = shown_style(choices);
    rsx! {
        div { class: "home-preview", aria_hidden: "true",
            Hero { face: sample("Breaking Bad", "3×05 · Say My Name", style), colours: colours() }
            Row { face: sample("Better Call Saul", "2×03 · Amarillo", style), colours: colours() }
        }
    }
}

/// The style being looked at, else the saved one.
pub fn shown_style(choices: Choices) -> ProgressStyle {
    let looked_at = *choices.looked_at.read();
    looked_at.unwrap_or_else(|| *choices.style.read().confirmed())
}

fn sample(title: &str, meta: &str, style: ProgressStyle) -> Face {
    Face {
        kind: Kind::TvShow,
        title: title.to_owned(),
        meta: meta.to_owned(),
        leaked: None,
        poster: None,
        backdrop: None,
        is_favorite: false,
        style,
        season: Some(SEASON),
        series: Some(SERIES),
    }
}

#[component]
fn Pickers(choices: Choices, palette: Vec<String>) -> Element {
    let words = use_words();
    let theme = use_context::<Signal<Theme>>();
    let defaults = use_memo(move || {
        let look = theme.read().look();
        ["accent_yellow", "accent_blue"].map(|name| look.get(name).to_string())
    });
    let [yellow, blue] = defaults();
    rsx! {
        ColourPicker {
            name: words.tr("Season progress color"), palette: palette.clone(), fallback: yellow,
            current: choices.season.read().value().clone(),
            onpick: move |colour| choices.pick_colour(Figure::Season, colour),
        }
        ColourPicker {
            name: words.tr("Series progress color"), palette, fallback: blue,
            current: choices.series.read().value().clone(),
            onpick: move |colour| choices.pick_colour(Figure::Series, colour),
        }
    }
}

#[component]
fn NeedsPremium() -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    rsx! {
        p { class: "home-locked",
            Icon { symbol: Symbol::Lock, size: 16 }
            {words.tr("Custom colors are a Premium feature.")}
        }
        button { class: "home-outlined home-with-icon", r#type: "button", onclick: move |_| nav.go(Screen::Premium),
            Icon { symbol: Symbol::Premium, size: 18 }
            {words.tr("Unlock with Premium")}
        }
    }
}
