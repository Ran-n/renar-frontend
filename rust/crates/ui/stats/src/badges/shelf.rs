/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:36.800332
+ Revised: 	2026/12/25 02:50:36.800332
*/

//! The badges on a profile: the days in a row, and one tile for each badge.
//!
//! It loads by itself, so one that fails leaves the rest of the profile alone. The server decides who may see it.

use dioxus::prelude::*;
use renar_model_api::{Badge, Streak};
use renar_model_i18n::fill;
use renar_platform_api::{Api, ApiError};
use renar_ui_auth::ended;
use renar_ui_shared::{Loading, Nav, Screen, use_words};

use super::BadgeQueue;
use super::art::Art;
use super::words::{caption, grouped, name, public, streak_line, tier_name};
use crate::fresh::use_fresh;
use crate::pieces::Failure;

/// Tiles shown before the reader asks for all.
const AT_FIRST: usize = 8;

#[derive(Debug, Clone, PartialEq)]
enum Shelf {
    Loading,
    /// No such profile for this reader, or a suspended one, which the screen says by itself.
    Gone,
    Failed(ApiError),
    /// Each badge with its tiers.
    Ready(Vec<Vec<Badge>>, Streak),
}

/// The shelf of the reader `user`, or the signed-in reader's own.
async fn load(user: Option<i64>) -> Result<(Vec<Badge>, Streak), ApiError> {
    let api = consume_context::<Api>();
    match user {
        Some(user) => api
            .badges_of(user)
            .await
            .map(|shelf| (shelf.badges, shelf.streak)),
        None => api.my_badges().await.map(|shelf| {
            let badges = shelf.badges.into_iter().map(public).collect();
            (badges, shelf.streak)
        }),
    }
}

/// Loads the shelf into `shelf`. One already there stays until the new one comes, and when it doesn't.
fn fill_in(mut shelf: Signal<Shelf>, user: Option<i64>) {
    if !matches!(*shelf.peek(), Shelf::Ready(..)) {
        shelf.set(Shelf::Loading);
    }
    spawn(async move {
        let new = match load(user).await {
            Ok((badges, streak)) => Shelf::Ready(grouped(badges), streak),
            Err(ApiError::Refused {
                status: 404 | 410, ..
            }) => Shelf::Gone,
            Err(ApiError::SessionOver) => return,
            Err(error) if ended(&error) => return,
            Err(error) => {
                tracing::warn!(%error, "the badges didn't load");
                if matches!(*shelf.peek(), Shelf::Ready(..)) {
                    return;
                }
                Shelf::Failed(error)
            }
        };
        if *shelf.peek() != new {
            shelf.set(new);
        }
    });
}

/// The badges of the reader with the id `user`; without one the signed-in reader's own, for the profile's tab.
#[component]
pub fn BadgeShelf(user: Option<i64>) -> Element {
    let words = use_words();
    let shelf = use_signal(|| Shelf::Loading);
    use_hook(|| {
        if user.is_some() {
            fill_in(shelf, user);
        }
    });
    use_fresh(Screen::Profile, move || {
        if user.is_none() {
            fill_in(shelf, None);
        }
    });
    let body = match &*shelf.read() {
        Shelf::Gone => return rsx! {},
        Shelf::Loading => rsx! { Loading {} },
        Shelf::Failed(error) => rsx! {
            Failure { text: words.error(error), onretry: move |()| fill_in(shelf, user) }
        },
        Shelf::Ready(badges, streak) => rsx! {
            p { class: "dim", {streak_line(streak, words.lang())} }
            Tiles { badges: badges.clone() }
        },
    };
    rsx! {
        section { class: "stats-shelf",
            h2 { {words.tr("Badges")} }
            {body}
        }
    }
}

#[component]
fn Tiles(badges: Vec<Vec<Badge>>) -> Element {
    let words = use_words();
    let mut all = use_signal(|| false);
    let count = badges.len();
    let shown = if all() { count } else { AT_FIRST };
    if count == 0 {
        return rsx! { p { class: "dim", {words.tr("No badges yet")} } };
    }
    rsx! {
        div { class: "stats-tiles",
            for tiers in badges.iter().take(shown) {
                Tile { key: "{tiers[0].id}", tiers: tiers.clone() }
            }
        }
        if count > shown {
            button { class: "stats-text", r#type: "button", onclick: move |_| all.set(true),
                {fill(words.tr("Show all {n}"), &[("n", &count.to_string())])}
            }
        }
    }
}

/// One badge in its highest tier; a press opens it up close.
#[component]
fn Tile(tiers: Vec<Badge>) -> Element {
    let lang = use_words().lang();
    let nav = use_context::<Nav>();
    let queue = use_context::<BadgeQueue>();
    let best = tiers[0].clone();
    rsx! {
        button { class: "stats-tile", r#type: "button", title: tier_name(&best, lang),
            onclick: move |_| nav.go(queue.up_close(tiers.clone())),
            Art { badge: best.clone(), size: 56 }
            b { {name(&best, lang)} }
            small { {caption(&best, lang)} }
        }
    }
}
