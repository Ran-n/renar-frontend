/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:43.214016
+ Revised: 	2026/12/25 15:42:57.353912
*/

//! Where the reader stands among everyone, by each thing there is a ranking of.

use dioxus::prelude::*;
use renar_model_api::{Ranking, RankingMetric};
use renar_model_i18n::fill;
use renar_platform_api::{Api, ApiError};
use renar_platform_settings::Settings;
use renar_ui_auth::ended;
use renar_ui_shared::{Icon, Loading, Nav, Screen, Symbol, Words, use_words};

use crate::fresh::use_fresh;
use crate::pieces::{Failure, LockedRow, Page, own_key};
use crate::wording::{shown_rank, standing, watch_time};

/// The metric last picked; the reader's id follows it.
const METRIC: &str = "renar.ranking.metric";

#[derive(Debug, Clone, PartialEq)]
enum State {
    Loading,
    /// Only premium accounts are told.
    Locked,
    /// Asking for this metric, or for the server's own choice, failed.
    Failed(Option<String>),
    At(Ranking),
}

/// The screen's state.
#[derive(Clone, Copy, PartialEq)]
struct Board {
    state: Signal<State>,
    /// The metrics there are and the open one, from the last answer: they stay when the next one doesn't come.
    known: Signal<Option<(Vec<RankingMetric>, String)>>,
    /// Counts loads: the last tab pressed wins.
    load: Signal<u64>,
}

impl Board {
    fn pick(self, metric: String) {
        consume_context::<Settings>().set(&own_key(METRIC), &metric);
        self.ask(Some(metric));
    }

    /// Asks again for the metric kept on this device.
    fn refresh(self) {
        let saved = consume_context::<Settings>().get::<String>(&own_key(METRIC));
        self.ask(saved.filter(|metric| !metric.is_empty()));
    }

    fn ask(mut self, metric: Option<String>) {
        let load = *self.load.peek() + 1;
        self.load.set(load);
        // what is shown already stays while it is asked for again
        let shown = matches!(&*self.state.peek(), State::At(ranking) if metric.as_ref().is_none_or(|metric| *metric == ranking.metric));
        if !shown {
            self.state.set(State::Loading);
        }
        spawn(async move {
            let answer = consume_context::<Api>().ranking(metric.as_deref()).await;
            if *self.load.peek() == load {
                self.take(answer, metric);
            }
        });
    }

    fn take(mut self, answer: Result<Ranking, ApiError>, metric: Option<String>) {
        let state = match answer {
            Ok(ranking) => {
                let known = (ranking.metrics.clone(), ranking.metric.clone());
                self.known.set(Some(known));
                State::At(ranking)
            }
            Err(ApiError::Refused { status: 403, .. }) => State::Locked,
            Err(ApiError::SessionOver) => return,
            Err(error) if ended(&error) => return,
            Err(error) => {
                tracing::warn!(%error, "could not load the ranking");
                State::Failed(metric)
            }
        };
        self.state.set(state);
    }

    /// The tabs to draw and the open one; none while there is only one metric.
    fn tabs(self) -> Option<(Vec<RankingMetric>, String)> {
        let (metrics, last) = self.known.read().clone().filter(|(all, _)| all.len() > 1)?;
        let open = match &*self.state.read() {
            State::Loading | State::Locked => return None,
            State::At(ranking) => ranking.metric.clone(),
            State::Failed(metric) => {
                let asked = metric.clone();
                asked
                    .filter(|key| metrics.iter().any(|metric| metric.key == *key))
                    .unwrap_or(last)
            }
        };
        Some((metrics, open))
    }
}

/// The reader's place in each ranking.
#[component]
pub fn RankingScreen() -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let board = Board {
        state: use_signal(|| State::Loading),
        known: use_signal(|| None),
        load: use_signal(|| 0),
    };
    use_fresh(Screen::Ranking, move || board.refresh());
    let tabs = board.tabs();
    let alone = tabs.is_none();
    rsx! {
        Page { title: words.tr("Ranking"),
            main { class: "page stats-page",
                if let Some((metrics, open)) = tabs {
                    Metrics { metrics, open, onpick: move |metric| board.pick(metric) }
                }
                match (board.state)() {
                    State::Loading => rsx! { Loading {} },
                    State::Locked => rsx! {
                        LockedRow { title: words.tr("Rankings are a premium feature"),
                            subtitle: words.tr("Tap to see what premium unlocks"), onclick: move |()| nav.go(Screen::Premium),
                        }
                    },
                    State::Failed(metric) => rsx! {
                        Failure { text: words.tr("Could not load ranking"), onretry: move |()| board.ask(metric.clone()) }
                    },
                    State::At(ranking) => rsx! { Place { ranking, names_metric: alone } },
                }
            }
        }
    }
}

#[component]
fn Metrics(metrics: Vec<RankingMetric>, open: String, onpick: EventHandler<String>) -> Element {
    rsx! {
        div { class: "tabs stats-metrics sideways", role: "tablist",
            for metric in metrics {
                Metric { key: "{metric.key}", is_open: metric.key == open, metric, onpick }
            }
        }
    }
}

#[component]
fn Metric(metric: RankingMetric, is_open: bool, onpick: EventHandler<String>) -> Element {
    let words = use_words();
    let name = words.lang().tr(&metric.label).to_owned();
    rsx! {
        button { r#type: "button", role: "tab", aria_selected: is_open, class: if is_open { "on" },
            onclick: move |_| onpick.call(metric.key.clone()),
            {name}
        }
    }
}

/// "of 100 · top 3.0%".
fn among(ranking: &Ranking, words: Words) -> String {
    let total = ranking.total_users.to_string();
    match standing(ranking.rank, ranking.total_users, words.lang()) {
        Some(standing) => fill(
            words.tr("of {total} · {standing}"),
            &[("total", &total), ("standing", &standing)],
        ),
        None => fill(words.tr("of {total}"), &[("total", &total)]),
    }
}

#[component]
fn Place(ranking: Ranking, names_metric: bool) -> Element {
    let words = use_words();
    let lang = words.lang();
    let value = if ranking.unit == "minutes" {
        watch_time(ranking.value, lang)
    } else {
        ranking.value.to_string()
    };
    rsx! {
        div { class: "stats-hero",
            if names_metric {
                b { {lang.tr(&ranking.label).to_owned()} }
            }
            strong { class: "stats-huge", "#{shown_rank(ranking.rank, ranking.total_users)}" }
            span { class: "dim", {among(&ranking, words)} }
            div { class: "stats-value",
                span { class: "stats-yellow", Icon { symbol: Symbol::Trophy, size: 16 } }
                b { {value} }
            }
        }
    }
}
