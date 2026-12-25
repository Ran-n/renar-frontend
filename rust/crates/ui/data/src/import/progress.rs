/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.085703
+ Revised: 	2026/12/25 02:50:28.085703
*/

//! How far an import is.

use dioxus::prelude::*;
use renar_model_api::ImportStatus;
use renar_ui_shared::{Icon, Symbol, use_words};

use super::kinds::{Stage, kind};

/// How far one stage is.
#[derive(Debug, Clone, Copy, PartialEq)]
enum Mark {
    Done,
    /// Under way: how much of it, as far as the server can count.
    Now(Option<(i32, i32)>),
    Later,
}

/// How much of the stage under way is done.
fn counted(status: &ImportStatus) -> Option<(i32, i32)> {
    (status.total > 0).then_some((status.done, status.total))
}

fn share((done, total): (i32, i32)) -> f64 {
    f64::from(done) / f64::from(total)
}

fn current(status: &ImportStatus, stages: &[Stage]) -> Option<usize> {
    stages.iter().position(|(_, name)| *name == status.stage)
}

/// The mark of each of `stages`.
fn marks(status: &ImportStatus, stages: &[Stage]) -> Vec<Mark> {
    let now = current(status, stages);
    let mark = |at: usize| match now {
        Some(now) if at < now => Mark::Done,
        Some(now) if at == now => Mark::Now(counted(status)),
        _ => Mark::Later,
    };
    (0..stages.len()).map(mark).collect()
}

/// How much of everything is done, 0 to 1: every stage counts the same.
fn overall(status: &ImportStatus, stages: &[Stage]) -> f64 {
    let before = current(status, stages).and_then(|now| u32::try_from(now).ok());
    let all = u32::try_from(stages.len()).unwrap_or(0);
    match before {
        Some(before) if all > 0 => {
            let part = counted(status).map_or(0.0, share);
            (f64::from(before) + part) / f64::from(all)
        }
        _ => 0.0,
    }
}

fn width(share: f64) -> String {
    format!("width: {:.1}%;", share.clamp(0.0, 1.0) * 100.0)
}

/// The whole, and each stage.
#[component]
pub fn Progress(status: ImportStatus) -> Element {
    let words = use_words();
    let stages = kind(status.kind.as_deref()).stages;
    let whole = overall(&status, stages);
    rsx! {
        div { class: "data-progress",
            small { {words.tr("Overall progress")} }
            div { class: "line", role: "progressbar", aria_label: words.tr("Overall progress"),
                aria_valuenow: format!("{:.0}", whole * 100.0), aria_valuemin: "0", aria_valuemax: "100",
                i { style: width(whole) }
            }
            ul {
                for ((symbol , name) , mark) in stages.iter().copied().zip(marks(&status, stages)) {
                    Row { key: "{name}", symbol, name, mark }
                }
            }
        }
    }
}

#[component]
fn Row(symbol: Symbol, name: &'static str, mark: Mark) -> Element {
    let words = use_words();
    let (symbol, class) = match mark {
        Mark::Done => (Symbol::Check, "data-done"),
        Mark::Now(_) => (symbol, "data-now"),
        Mark::Later => (Symbol::Circle, ""),
    };
    rsx! {
        li { class,
            Icon { symbol, size: 18 }
            div {
                {words.tr(name)}
                match mark {
                    Mark::Now(Some(counted)) => rsx! {
                        div { class: "line", i { style: width(share(counted)) } }
                        small { "{counted.0}/{counted.1}" }
                    },
                    Mark::Now(None) => rsx! { div { class: "line data-endless", i {} } },
                    Mark::Done | Mark::Later => rsx! {},
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::ImportStatus;

    use super::super::kinds::kind;
    use super::{Mark, marks, overall};

    fn at(stage: &str, done: i32, total: i32) -> ImportStatus {
        ImportStatus {
            stage: stage.into(),
            finished: false,
            error: None,
            summary: None,
            done,
            total,
            kind: Some("tvtime".into()),
        }
    }

    #[test]
    fn the_stages_before_the_current_one_are_done_and_the_others_wait() {
        let stages = kind(Some("tvtime")).stages;
        let marks = marks(&at("Matching movies", 3, 4), stages);
        assert_eq!(
            marks,
            [
                Mark::Done,
                Mark::Done,
                Mark::Now(Some((3, 4))),
                Mark::Later,
                Mark::Later
            ]
        );
    }

    #[test]
    fn a_stage_counts_as_much_as_any_other() {
        let stages = kind(Some("tvtime")).stages;
        let overall = |stage, done, total| overall(&at(stage, done, total), stages);
        assert!((overall("Matching movies", 1, 2) - 0.5).abs() < 1e-9);
        assert!((overall("Matching movies", 0, 0) - 0.4).abs() < 1e-9);
        assert!(overall("Starting", 1, 2).abs() < 1e-9);
    }

    #[test]
    fn a_kind_this_version_does_not_know_shows_no_stages() {
        assert!(marks(&at("Anything", 1, 2), kind(Some("new")).stages).is_empty());
    }
}
