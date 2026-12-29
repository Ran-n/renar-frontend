/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 14:58:09.767405
+ Revised: 	2026/12/29 15:35:25.994295
*/

//! Every badge somebody has: the last whole year, a row for each kind, and filters by kind and level.

use dioxus::prelude::*;
use renar_model_api::Badge;
use renar_model_i18n::{Lang, fill};
use renar_platform_settings::Settings;
use renar_ui_shared::{Icon, Loading, Nav, Screen, Symbol, use_words};

use super::BadgeQueue;
use super::art::Art;
use super::held::{Held, fill_in};
use super::kinds::{Filter, Kind};
use super::level::{Level, STREAK, YEAR};
use super::words::{about, level_name, name, reason};
use crate::fresh::use_fresh;
use crate::pieces::{Failure, Page};

/// The badges a row shows; the rest are behind its name.
const IN_A_ROW: usize = 12;

/// The badges of the reader with the id `user`; without one the signed-in reader's own.
#[component]
pub fn BadgesScreen(user: Option<i64>) -> Element {
    let words = use_words();
    let held = use_signal(|| Held::Loading);
    let mut picked = use_signal(|| Filter::restore(&consume_context::<Settings>()));
    use_fresh(Screen::Badges(user), move || fill_in(held, user));
    let onpick = move |filter: Filter| {
        filter.save(&consume_context::<Settings>());
        picked.set(filter);
    };
    let held_now = held.read();
    rsx! {
        Page { title: words.tr("Badges"),
            match &*held_now {
                Held::Loading => rsx! { Loading {} },
                Held::Failed(error) => rsx! {
                    main { class: "page stats-page",
                        Failure { text: words.error(error), onretry: move |()| fill_in(held, user) }
                    }
                },
                Held::Ready(badges) if !badges.is_empty() => rsx! {
                    All { badges: badges.clone(), filter: picked().among(badges), onpick }
                },
                Held::Ready(_) | Held::Gone => rsx! {
                    main { class: "page stats-page", p { class: "dim", {words.tr("No badges yet")} } }
                },
            }
        }
    }
}

#[component]
fn All(badges: Vec<Vec<Badge>>, filter: Filter, onpick: EventHandler<Filter>) -> Element {
    let taken = |filter: Filter| {
        let mut badges = badges.clone();
        badges.retain(|tiers| filter.takes(&tiers[0]));
        badges
    };
    let is_whole = filter == Filter::default();
    let year = badges.iter().find(|tiers| tiers[0].code == YEAR);
    let year = year.filter(|_| is_whole).cloned();
    let rows = Kind::ALL.map(|kind| {
        let mut row = taken(Filter {
            kind: Some(kind),
            ..filter
        });
        row.retain(|tiers| Some(tiers) != year.as_ref());
        (kind, row)
    });
    rsx! {
        Pickers { badges: badges.clone(), filter, onpick }
        main { class: "page stats-badges",
            if filter.kind.is_some() {
                div { class: "stats-wall",
                    for tiers in taken(filter) {
                        Tile { key: "{tiers[0].id}", tiers }
                    }
                }
            } else {
                if let Some(tiers) = year {
                    Year { tiers }
                }
                for (kind, row) in rows {
                    if !row.is_empty() {
                        Row { key: "{kind.name()}", kind, badges: row, onpick: move |()| onpick.call(Filter { kind: Some(kind), ..filter }) }
                    }
                }
            }
        }
    }
}

/// The kinds and the levels there are, the best first, with how many badges each has. A level without any isn't named:
/// one of them is secret.
#[component]
fn Pickers(badges: Vec<Vec<Badge>>, filter: Filter, onpick: EventHandler<Filter>) -> Element {
    let words = use_words();
    let count = |filter: Filter| {
        badges
            .iter()
            .filter(|tiers| filter.takes(&tiers[0]))
            .count()
    };
    let kinds = Kind::ALL.map(|kind| {
        (
            kind,
            count(Filter {
                kind: Some(kind),
                level: None,
            }),
        )
    });
    let levels = Level::LADDER.map(|level| {
        (
            level,
            count(Filter {
                level: Some(level),
                ..filter
            }),
        )
    });
    rsx! {
        div { class: "chips sideways",
            button { r#type: "button", class: if filter.kind.is_none() { "on" }, aria_pressed: filter.kind.is_none(),
                onclick: move |_| onpick.call(Filter { kind: None, ..filter }),
                {words.tr("All")} " {badges.len()}"
            }
            for (kind, count) in kinds {
                if count > 0 {
                    button { key: "{kind.name()}", r#type: "button", class: if filter.kind == Some(kind) { "on" },
                        aria_pressed: filter.kind == Some(kind),
                        onclick: move |_| onpick.call(Filter { kind: Some(kind), ..filter }),
                        {words.tr(kind.name())} " {count}"
                    }
                }
            }
        }
        div { class: "stats-metals sideways",
            for (level, count) in levels.into_iter().rev() {
                if count > 0 {
                    button { key: "{level.name()}", r#type: "button", class: if filter.level == Some(level) { "stats-on" },
                        aria_pressed: filter.level == Some(level),
                        onclick: move |_| {
                            let other = Some(level).filter(|_| filter.level != Some(level));
                            onpick.call(Filter { level: other, ..filter });
                        },
                        i { class: level.look() }
                        {words.tr(level.name())} " {count}"
                    }
                }
            }
        }
    }
}

/// Opens a badge up close, with every tier of it.
fn use_opener(tiers: Vec<Badge>) -> impl FnMut(MouseEvent) + 'static {
    let nav = use_context::<Nav>();
    let queue = use_context::<BadgeQueue>();
    move |_| nav.go(queue.up_close(tiers.clone()))
}

/// The last whole year, larger than the rest.
#[component]
fn Year(tiers: Vec<Badge>) -> Element {
    let lang = use_words().lang();
    let badge = tiers[0].clone();
    let onclick = use_opener(tiers);
    rsx! {
        button { class: "stats-year", r#type: "button", onclick,
            Art { badge: badge.clone(), size: 96 }
            span { class: "stats-grow",
                b { {name(&badge, lang)} }
                strong { "{badge.tier}" }
                small { {reason(&badge, lang)} }
            }
        }
    }
}

/// The badges of one kind, the best first; its name shows them all.
#[component]
fn Row(kind: Kind, badges: Vec<Vec<Badge>>, onpick: EventHandler) -> Element {
    let words = use_words();
    let count = badges.len();
    rsx! {
        section {
            button { class: "stats-kind", r#type: "button", onclick: move |_| onpick.call(()),
                h2 { {words.tr(kind.name())} }
                span { "{count}" }
                Icon { symbol: Symbol::Chevron, size: 20 }
            }
            div { class: "stats-row sideways",
                for tiers in badges.into_iter().take(IN_A_ROW) {
                    Tile { key: "{tiers[0].id}", tiers }
                }
            }
        }
    }
}

/// "Bronze · 30 days".
fn streak_line(badge: &Badge, lang: Lang) -> String {
    let days = fill(lang.tr("{n} days"), &[("n", &badge.tier.to_string())]);
    level_name(badge, lang).map_or_else(|| days.clone(), |level| format!("{level} · {days}"))
}

/// One badge in its highest tier: the series it is about or its name, and its level or what it took.
#[component]
fn Tile(tiers: Vec<Badge>) -> Element {
    let lang = use_words().lang();
    let badge = tiers[0].clone();
    let onclick = use_opener(tiers);
    let below = match badge.code.as_str() {
        STREAK => Some(streak_line(&badge, lang)),
        YEAR => about(&badge),
        _ => level_name(&badge, lang),
    };
    let first = badge
        .title
        .as_ref()
        .map_or_else(|| name(&badge, lang), |title| title.title.clone());
    let kind = name(&badge, lang);
    let said =
        level_name(&badge, lang).map_or_else(|| kind.clone(), |level| format!("{kind}, {level}"));
    rsx! {
        button { class: "stats-tile", r#type: "button", title: said, onclick,
            Art { badge, size: 72 }
            span { {first} }
            if let Some(below) = below {
                small { {below} }
            }
        }
    }
}
