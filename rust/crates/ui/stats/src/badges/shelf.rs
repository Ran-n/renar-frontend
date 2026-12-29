/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:36.800332
+ Revised: 	2026/12/29 15:35:26.027571
*/

//! The badges on a profile: the best few, and the way to all of them.
//!
//! It loads by itself, so one that fails leaves the rest of the profile alone.

use dioxus::prelude::*;
use renar_model_api::Badge;
use renar_model_i18n::fill;
use renar_ui_shared::{Icon, Loading, Nav, Screen, Symbol, use_words};

use super::BadgeQueue;
use super::art::Art;
use super::held::{Held, fill_in};
use super::kinds::few;
use super::words::{caption, level_name, name};
use crate::fresh::use_fresh;
use crate::pieces::Failure;

/// The badges of the reader with the id `user`; without one the signed-in reader's own, for the profile's tab.
#[component]
pub fn BadgeShelf(user: Option<i64>) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let held = use_signal(|| Held::Loading);
    use_hook(|| {
        if user.is_some() {
            fill_in(held, user);
        }
    });
    use_fresh(Screen::Profile, move || {
        if user.is_none() {
            fill_in(held, None);
        }
    });
    let held_now = held.read();
    let count = match &*held_now {
        Held::Gone => return rsx! {},
        Held::Ready(badges) => badges.len(),
        Held::Loading | Held::Failed(_) => 0,
    };
    rsx! {
        section { class: "stats-shelf",
            header {
                h2 { {words.tr("Badges")} }
                if count > 0 {
                    button { class: "stats-text", r#type: "button", onclick: move |_| nav.go(Screen::Badges(user)),
                        {fill(words.tr("Show all {n}"), &[("n", &count.to_string())])}
                        Icon { symbol: Symbol::Chevron, size: 18 }
                    }
                }
            }
            match &*held_now {
                Held::Loading | Held::Gone => rsx! { Loading {} },
                Held::Failed(error) => rsx! {
                    Failure { text: words.error(error), onretry: move |()| fill_in(held, user) }
                },
                Held::Ready(badges) if badges.is_empty() => rsx! {
                    p { class: "dim", {words.tr("No badges yet")} }
                },
                Held::Ready(badges) => rsx! {
                    div { class: "stats-few",
                        for tiers in few(badges) {
                            One { key: "{tiers[0].id}", tiers }
                        }
                    }
                },
            }
        }
    }
}

/// One badge with its level and without its name; a press opens it up close.
#[component]
fn One(tiers: Vec<Badge>) -> Element {
    let lang = use_words().lang();
    let nav = use_context::<Nav>();
    let queue = use_context::<BadgeQueue>();
    let best = tiers[0].clone();
    let level = level_name(&best, lang);
    let parts = [
        Some(name(&best, lang)),
        level.clone(),
        Some(caption(&best, lang)),
    ];
    let said = parts.into_iter().flatten().collect::<Vec<_>>().join(", ");
    rsx! {
        button { r#type: "button", title: said.clone(), aria_label: said, onclick: move |_| nav.go(queue.up_close(tiers.clone())),
            Art { badge: best, size: 56 }
            if let Some(level) = level {
                small { {level} }
            }
        }
    }
}
