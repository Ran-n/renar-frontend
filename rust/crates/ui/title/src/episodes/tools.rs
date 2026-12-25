/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.432242
+ Revised: 	2026/12/25 14:19:38.747901
*/

//! The row over the episodes: which season, and what can be done with all of it.

use dioxus::prelude::*;
use renar_model_i18n::fill;
use renar_ui_lists::MenuItem;
use renar_ui_shared::{Dialog, Icon, IconButton, Symbol, Words, use_words};
use renar_ui_talk::RatingArc;

use crate::asks::Ask;
use crate::history::Mark;
use crate::marks::spot;
use crate::page::{Answer, Job, use_this_page};
use crate::share::GradeSource;

/// "Season 2 · 8 eps".
fn season_text(name: &str, episodes: i32, words: Words) -> String {
    let text = if episodes == 1 {
        words.tr("{name} · {n} ep")
    } else {
        words.tr("{name} · {n} eps")
    };
    fill(text, &[("name", name), ("n", &episodes.to_string())])
}

#[component]
pub fn Tools() -> Element {
    let page = use_this_page();
    let known = page.history.read().came().is_some() && page.entry.read().is_some();
    rsx! {
        div { class: "title-tools",
            PickSeason {}
            if known {
                MarkSeason {}
                MarkShow {}
                RateSeason {}
            }
            IconButton { symbol: Symbol::Share, label: "Share season", onclick: move |_| page.share_season() }
            ShareGrades {}
        }
    }
}

/// Shares the grid of the series' grades; whose grades is picked here, when it is shared. The reader's own are only
/// there for a series of their library.
#[component]
fn ShareGrades() -> Element {
    let words = use_words();
    let page = use_this_page();
    let mut open = use_signal(|| false);
    let owned = page.entry.read().is_some();
    let sources = GradeSource::ALL
        .into_iter()
        .filter(|source| owned || *source != GradeSource::Own);
    rsx! {
        IconButton { symbol: Symbol::Grid, label: "Share episode grades", onclick: move |_| open.set(true) }
        if open() {
            Dialog {
                title: words.tr("Share episode grades"), onclose: move |()| open.set(false),
                actions: rsx! {
                    button { class: "text", r#type: "button", onclick: move |_| open.set(false), {words.tr("Close")} }
                },
                div { class: "options",
                    for source in sources {
                        MenuItem {
                            key: "{source.label()}", symbol: source.symbol(), text: words.tr(source.label()),
                            onpick: move |()| {
                                open.set(false);
                                page.share_grades(source);
                            },
                        }
                    }
                }
            }
        }
    }
}

#[component]
fn PickSeason() -> Element {
    let words = use_words();
    let page = use_this_page();
    let details = page.details.read();
    let seasons = details.came().and_then(|details| details.seasons.as_ref());
    let open = (page.season)();
    rsx! {
        label { class: "title-select title-season",
            span { {words.tr("Season")} }
            select {
                onchange: move |event| {
                    if let Ok(season) = event.value().parse() {
                        page.open_season(season);
                    }
                },
                for season in seasons.into_iter().flatten() {
                    option { key: "{season.season}", value: "{season.season}", selected: open == Some(season.season),
                        {season_text(&season.name, season.episode_count, words)}
                    }
                }
            }
        }
    }
}

/// A button of the row, whose name says what it does now.
#[component]
fn Tool(
    name: String,
    on: bool,
    disabled: bool,
    onclick: EventHandler,
    children: Element,
) -> Element {
    rsx! {
        button {
            class: if on { "icon-button title-tool on" } else { "icon-button title-tool" }, r#type: "button",
            title: name.clone(), aria_label: name, disabled, onclick: move |_| onclick.call(()),
            {children}
        }
    }
}

#[component]
fn MarkSeason() -> Element {
    let words = use_words();
    let page = use_this_page();
    let all = use_memo(move || {
        let (seasons, history) = (page.seasons.read(), page.history.read());
        let answer = page.season.read().and_then(|season| seasons.get(&season));
        let episodes = answer.and_then(Answer::came)?;
        let watched = &history.came()?.watched;
        Some(
            !episodes.is_empty()
                && episodes
                    .iter()
                    .all(|episode| watched.contains_key(&spot(episode))),
        )
    });
    let Some(all) = all() else { return rsx! {} };
    let name = if all {
        words.tr("Unmark season as watched")
    } else {
        words.tr("Mark season watched")
    };
    rsx! {
        Tool {
            name, on: all, disabled: page.is_busy(Job::Season),
            onclick: move |()| if all {
                page.open(Ask::UnmarkSeason);
            } else {
                page.once(Job::Season, page.mark_season(Mark::Watched));
            },
            Icon { symbol: if all { Symbol::Check } else { Symbol::CheckOutline } }
        }
    }
}

#[component]
fn MarkShow() -> Element {
    let words = use_words();
    let page = use_this_page();
    let all = page.entry.read().as_ref().and_then(|entry| {
        let total = entry.total_episodes.filter(|&total| total > 0)?;
        Some(entry.episodes_watched >= total)
    });
    let Some(all) = all else { return rsx! {} };
    let name = if all {
        words.tr("Unmark whole show as watched")
    } else {
        words.tr("Mark whole show watched")
    };
    rsx! {
        Tool {
            name, on: all, disabled: page.is_busy(Job::Show),
            onclick: move |()| if all {
                page.open(Ask::UnmarkShow);
            } else {
                page.once(Job::Show, page.mark_show(Mark::Watched));
            },
            Icon { symbol: Symbol::CheckAll }
        }
    }
}

/// Grades the season, once every episode of it that is out was watched.
#[component]
fn RateSeason() -> Element {
    let words = use_words();
    let page = use_this_page();
    let history = page.history.read();
    let open = (page.season)();
    let finished = open.and_then(|season| {
        history
            .came()
            .filter(|history| history.completed.contains(&season))
    });
    let (Some(season), Some(history)) = (open, finished) else {
        return rsx! {};
    };
    let rating = history.grades.get(&season).copied();
    let name = rating.map_or_else(
        || words.tr("Rate season").to_owned(),
        |rating| {
            fill(
                words.tr("Season rating: {n}"),
                &[("n", &rating.to_string())],
            )
        },
    );
    rsx! {
        Tool { name, on: false, disabled: false, onclick: move |()| page.open(Ask::RateSeason(season)),
            RatingArc { rating }
        }
    }
}
