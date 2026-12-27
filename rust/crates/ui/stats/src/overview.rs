/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:42.975819
+ Revised: 	2026/12/27 16:14:53.695144
*/

//! The tab of statistics: the time spent watching, and the ways into everything else that is counted.

use dioxus::prelude::*;
use renar_model_api::{Ranking, Stats};
use renar_model_i18n::fill;
use renar_ui_shared::{Icon, MARK, Nav, Screen, Symbol, Words, use_words};

use crate::Numbers;
use crate::fresh::use_fresh;
use crate::numbers::{Standing, use_numbers};
use crate::pieces::{Accent, Figure, LinkRow, LockedRow, Waiting};
use crate::streak::{Daily, StreakNow};
use crate::wording::{shown_rank, standing, watch_time};

/// The statistics, without the tab bar under them.
#[component]
pub fn StatsScreen() -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let numbers = use_numbers(Screen::Stats);
    use_fresh(Screen::Stats, move || {
        numbers.rank();
        numbers.streak.refresh();
    });
    rsx! {
        header { class: "bar",
            button { class: "icon-button stats-home", r#type: "button", aria_label: words.tr("Home"), title: words.tr("Home"),
                onclick: move |_| nav.go(Screen::Home), dangerous_inner_html: MARK,
            }
            h1 { {words.tr("Stats")} }
        }
        main { class: "page stats-page",
            if let Some(stats) = (numbers.stats)() {
                Hero { total: stats.total_watch_minutes, films: stats.film_minutes, series: stats.tv_minutes, numbers }
                RankingRow { numbers }
                h2 { {words.tr("Overview")} }
                Counts { stats: stats.clone() }
                h2 { {words.tr("Explore")} }
                Links { stats, streak: numbers.streak }
            } else {
                Waiting { numbers,
                    onretry: move |()| {
                        numbers.refresh();
                        numbers.rank();
                        numbers.streak.refresh();
                    },
                }
            }
        }
    }
}

/// The time spent watching, whole and by kind.
#[component]
fn Hero(total: i32, films: i32, series: i32, numbers: Numbers) -> Element {
    let words = use_words();
    let lang = words.lang();
    rsx! {
        div { class: "stats-hero",
            div { class: "stats-total",
                span { {words.tr("TOTAL WATCH TIME")} }
                RankBadge { numbers }
            }
            strong { {watch_time(total, lang)} }
            div { class: "stats-kinds",
                Icon { symbol: Symbol::Film, size: 14 }
                span { {watch_time(films, lang)} }
                Icon { symbol: Symbol::Tv, size: 14 }
                span { {watch_time(series, lang)} }
            }
        }
    }
}

/// The place in the ranking, small beside the time; a lock for an account that isn't told.
#[component]
fn RankBadge(numbers: Numbers) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    match &*numbers.standing.read() {
        None => rsx! {},
        Some(Standing::Locked) => rsx! {
            button { class: "stats-rank", r#type: "button", title: words.tr("Premium unlocks your ranking"),
                aria_label: words.tr("Premium unlocks your ranking"), onclick: move |_| nav.go(Screen::Premium),
                Icon { symbol: Symbol::Lock, size: 12 }
            }
        },
        Some(Standing::At(ranking)) => {
            let rank = shown_rank(ranking.rank, ranking.total_users).to_string();
            rsx! {
                span { class: "stats-rank",
                    Icon { symbol: Symbol::Trophy, size: 10 }
                    span { {fill(words.tr("#{rank}"), &[("rank", &rank)])} }
                }
            }
        }
    }
}

/// "#3 of 100 · top 3.0%".
fn place(ranking: &Ranking, words: Words) -> String {
    let (rank, total) = (ranking.rank, ranking.total_users);
    let shown = shown_rank(rank, total).to_string();
    let all = total.to_string();
    let values = [("rank", shown.as_str()), ("total", all.as_str())];
    match standing(rank, total, words.lang()) {
        Some(standing) => {
            let [rank, total] = values;
            let values = [rank, total, ("standing", standing.as_str())];
            fill(words.tr("#{rank} of {total} · {standing}"), &values)
        }
        None => fill(words.tr("#{rank} of {total}"), &values),
    }
}

/// The way to the ranking, or to what opens it.
#[component]
fn RankingRow(numbers: Numbers) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    match &*numbers.standing.read() {
        None => rsx! {},
        Some(Standing::Locked) => rsx! {
            LockedRow { title: words.tr("Ranking"),
                subtitle: words.tr("Premium unlocks your rank by total watch time"),
                onclick: move |()| nav.go(Screen::Premium),
            }
        },
        Some(Standing::At(ranking)) => rsx! {
            LinkRow { symbol: Symbol::Trophy, accent: Accent::Yellow, title: words.lang().tr(&ranking.label).to_owned(),
                subtitle: place(ranking, words), onclick: move |()| nav.go(Screen::Ranking),
            }
        },
    }
}

#[component]
fn Counts(stats: Stats) -> Element {
    let text = |count: i32| count.to_string();
    rsx! {
        div { class: "stats-figures",
            Figure { symbol: Symbol::Film, accent: Accent::Blue, value: text(stats.films_watched), label: "Films watched" }
            Figure { symbol: Symbol::Tv, accent: Accent::Green, value: text(stats.episodes_watched), label: "Episodes watched" }
            Figure { symbol: Symbol::CheckAll, accent: Accent::Purple, value: text(stats.shows_completed), label: "Shows completed" }
            Figure { symbol: Symbol::Play, accent: Accent::Orange, value: text(stats.shows_watching), label: "Watching now" }
        }
        div { class: "stats-figures stats-three",
            Figure { symbol: Symbol::OpenBook, accent: Accent::Aqua, value: text(stats.books_read), label: "Books read" }
            Figure { symbol: Symbol::Reading, accent: Accent::Red, value: text(stats.books_reading), label: "Reading now" }
            Figure { symbol: Symbol::Layers, accent: Accent::Yellow, value: text(stats.pages_read), label: "Pages read" }
        }
    }
}

/// The last week and, once it is known, the daily streak.
fn activity(week: i32, streak: Option<Daily>, words: Words) -> String {
    let text = match (week, streak) {
        (1, Some(_)) => words.tr("1 ep · 7d · {streak}d streak"),
        (1, None) => words.tr("1 ep · 7d"),
        (_, Some(_)) => words.tr("{week} eps · 7d · {streak}d streak"),
        (_, None) => words.tr("{week} eps · 7d"),
    };
    let week = week.to_string();
    let streak = streak.map_or(0, |streak| streak.current).to_string();
    fill(text, &[("week", &week), ("streak", &streak)])
}

/// The average rating and how many there are.
fn ratings(stats: &Stats, words: Words) -> String {
    let average = stats.avg_rating.filter(|average| *average != 0);
    let average = average.map_or_else(|| "—".to_owned(), |average| average.to_string());
    let count: i32 = stats.rating_distribution.values().sum();
    fill(
        words.tr("Avg {avg} · {count} rated"),
        &[("avg", &average), ("count", &count.to_string())],
    )
}

/// The ways on: the log first, then what is drawn from it.
#[component]
fn Links(stats: Stats, streak: StreakNow) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let show = stats.most_watched_shows.first();
    let show = show.map_or(words.tr("No shows watched yet"), |show| &show.title);
    let genre = stats.top_genres.first();
    let genre = genre.map_or(words.tr("No genres yet"), |genre| words.genre(&genre.genre));
    rsx! {
        LinkRow { symbol: Symbol::OpenBook, accent: Accent::Blue, title: words.tr("Diary"),
            subtitle: words.tr("Everything you watched, day by day"), onclick: move |()| nav.go(Screen::Diary),
        }
        LinkRow { symbol: Symbol::Fire, accent: Accent::Orange, title: words.tr("Activity"),
            subtitle: activity(stats.episodes_last_7_days, (streak.daily)(), words), onclick: move |()| nav.go(Screen::StatsActivity),
        }
        LinkRow { symbol: Symbol::Tv, accent: Accent::Green, title: words.tr("Most watched shows"),
            subtitle: show.to_owned(), onclick: move |()| nav.go(Screen::StatsShows),
        }
        LinkRow { symbol: Symbol::Star, accent: Accent::Yellow, title: words.tr("Ratings"),
            subtitle: ratings(&stats, words), onclick: move |()| nav.go(Screen::StatsRatings),
        }
        LinkRow { symbol: Symbol::Category, accent: Accent::Purple, title: words.tr("Genres"),
            subtitle: genre.to_owned(), onclick: move |()| nav.go(Screen::StatsGenres),
        }
    }
}
