/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.432242
+ Revised: 	2026/12/28 09:28:27.390076
*/

//! The row over the episodes: which season, and what can be done with all of it.

use std::rc::Rc;

use dioxus::prelude::*;
use renar_model_i18n::fill;
use renar_ui_shared::{Icon, Symbol, Words, use_words};
use renar_ui_talk::RatingArc;

use crate::asks::Ask;
use crate::bar::ShareButton;
use crate::facts::is_all_marked;
use crate::history::Mark;
use crate::page::{Answer, Job, use_this_page};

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
            ShareButton { label: "Share season", onshare: move |()| page.share_season() }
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
    // of the episodes that can be marked, as the whole show's
    let marked = use_memo(move || {
        let (seasons, history) = (page.seasons.read(), page.history.read());
        let season = (*page.season.read())?;
        let episodes = seasons.get(&season).and_then(Answer::came)?;
        let episodes = episodes.iter().map(Rc::as_ref);
        Some(history.came()?.is_all_marked(season, episodes))
    });
    let Some(marked) = marked() else {
        return rsx! {};
    };
    let all = marked == Some(true);
    let name = if all {
        words.tr("Unmark season as watched")
    } else {
        words.tr("Mark season watched")
    };
    rsx! {
        Tool {
            name, on: all, disabled: marked.is_none() || page.is_busy(Job::Season),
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
    let all = page.entry.read().as_ref().and_then(is_all_marked);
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

#[cfg(test)]
mod tests {
    use std::rc::Rc;

    use dioxus::prelude::*;
    use renar_model_api::{Episode, Kind};
    use renar_ui_shared::Opening;
    use renar_ui_shared::testing::{told, use_app};

    use super::MarkSeason;
    use crate::history::{History, Mark};
    use crate::page::{Answer, use_page};

    const OUT: &str = "2001-01-01";
    const TO_COME: &str = "9000-01-01";

    /// The button over a season whose episodes are of `days`, and the numbers of those `watched`.
    #[component]
    fn Season(days: Vec<&'static str>, watched: Vec<i32>) -> Element {
        use_app();
        let series = Opening {
            kind: Kind::TvShow,
            title_id: Some(1),
            name: "Winter Meridian".into(),
            poster: None,
            entry: None,
            isbn: None,
        };
        let page = use_page(&series, None);
        use_hook(|| {
            let episode = |(number, day): (i32, &&str)| Episode {
                season: 1,
                episode: number,
                air_date: Some((*day).to_owned()),
                ..Episode::default()
            };
            let episodes: Vec<_> = (1..).zip(&days).map(|day| Rc::new(episode(day))).collect();
            let mut history = History::default();
            history.mark(&[(1, watched.clone())], Mark::Watched);
            let (mut seasons, mut season, mut known) = (page.seasons, page.season, page.history);
            seasons.write().insert(1, Answer::Came(Rc::new(episodes)));
            season.set(Some(1));
            known.set(Answer::Came(history));
        });
        rsx! { MarkSeason {} }
    }

    /// What the button says, and whether it can't be pressed.
    fn button(days: &[&'static str], watched: &[i32]) -> (String, bool) {
        let props = SeasonProps {
            days: days.to_vec(),
            watched: watched.to_vec(),
        };
        let drawn = VirtualDom::new_with_props(Season, props).rebuild_to_vec();
        let is_off = told(&drawn, "disabled") == ["true"];
        (told(&drawn, "title").remove(0), is_off)
    }

    /// With every episode that is out marked, it offered to mark them and did nothing.
    #[test]
    fn a_season_still_airing_can_be_unmarked_once_all_that_is_out_is_marked() {
        let (mark, unmark) = ("Mark season watched", "Unmark season as watched");
        let days = [OUT, OUT, TO_COME];
        assert_eq!(button(&days, &[1]), (mark.into(), false));
        assert_eq!(button(&days, &[1, 2]), (unmark.into(), false));
        assert_eq!(button(&[OUT], &[1]), (unmark.into(), false));
        assert_eq!(button(&[TO_COME, TO_COME], &[]), (mark.into(), true));
    }
}
