/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 05:31:36.243431
+ Revised: 	2026/12/28 16:33:09.344213
*/

//! The grades of every episode of a series at a glance: a column a season, a row an episode, each cell in its grade's
//! colour with the grade on it. Whose grades it shows is picked over it (`grades/source.rs`). It is shared from the
//! sheet the series itself is shared from, as one more picture of it (`grades/share.rs`).

mod grid;
mod share;
mod source;

use std::rc::Rc;

use dioxus::prelude::*;
use renar_model_api::{Episode, Kind};
use renar_ui_home::episode_label::{EPISODE_LETTER, EpisodeStyle, season_letter};
use renar_ui_shared::{
    Account, Change, Icon, IconButton, Loading, Nav, Opening, Screen, Symbol, grade_band,
    use_changes, use_return, use_words,
};
use renar_ui_talk::Failure;

use crate::bar::{BarName, ShareButton};
use crate::marks::spot;
use crate::page::{Answer, use_page, use_this_page};
use grid::{Column, Grid, entry_of, use_grid};
use source::{Grades, META, offered};

/// The button of a series' page that opens its grid, once it is known to have seasons.
#[component]
pub fn OpenGrades() -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let page = use_this_page();
    let has_seasons = use_memo(move || {
        let details = page.details.read();
        let seasons = details.came().and_then(|details| details.seasons.as_ref());
        seasons.is_some_and(|seasons| !seasons.is_empty())
    });
    if page.kind() != Kind::TvShow || !has_seasons() {
        return rsx! {};
    }
    rsx! {
        button { class: "title-outlined title-grades", r#type: "button",
            onclick: move |_| nav.go(Screen::Grades(Box::new(page.as_opening()))),
            Icon { symbol: Symbol::Grid, size: 18 }
            {words.tr("Episode grades")}
        }
    }
}

/// The grid of the series `title`.
#[component]
pub fn GradesScreen(title: Opening) -> Element {
    let page = use_page(&title, None);
    let grid = use_grid(&page);
    use_hook(|| grid.load());
    // a grade given on an episode's page counts here too
    use_return(Screen::Grades(Box::new(title)), move || grid.ask());
    // the page loads the seasons again by itself, not the grades
    use_changes(move |change| {
        if change == Change::Everything {
            grid.ask();
        }
    });
    rsx! {
        div { class: "screen",
            Bar {}
            Sources {}
            Offer {}
            Body {}
        }
    }
}

#[component]
fn Bar() -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let grid = use_context::<Grid>();
    let name = format!(
        "{} · {}",
        grid.page.shown_name(),
        words.tr("Episode grades")
    );
    rsx! {
        header { class: "bar",
            IconButton { symbol: Symbol::Back, label: "Back", onclick: move |_| nav.back() }
            BarName { name }
            ShareButton { label: "Share episode grades", disabled: !(grid.whole)(), onshare: move |()| grid.share() }
        }
    }
}

/// Whose grades are shown. The reader's own are only there for a series of their library.
#[component]
fn Sources() -> Element {
    let words = use_words();
    let grid = use_context::<Grid>();
    let shown = grid.source().key;
    rsx! {
        div { class: "chips sideways title-sources",
            for source in offered(entry_of(&grid.page)) {
                button {
                    key: "{source.key}", r#type: "button", aria_pressed: source.key == shown,
                    class: if source.key == shown { "on" }, onclick: move |_| grid.show(source.key),
                    {words.tr(source.name)}
                }
            }
        }
    }
}

/// The way to the metagrades from a grid that is mostly empty. It is only offered: whose grades are shown never changes by
/// itself.
#[component]
fn Offer() -> Element {
    let words = use_words();
    let grid = use_context::<Grid>();
    if !(grid.offers)() {
        return rsx! {};
    }
    rsx! {
        div { class: "title-offer",
            p { {words.tr("Most episodes have no grade here yet.")} }
            button { class: "text", r#type: "button", onclick: move |_| grid.show(META), {words.tr("See Metagrades")} }
        }
    }
}

#[component]
fn Body() -> Element {
    let words = use_words();
    let grid = use_context::<Grid>();
    if let Some(problem) = grid.problem() {
        return rsx! {
            div { class: "page", Failure { text: words.tr(problem), onretry: move |()| grid.load() } }
        };
    }
    let is_waiting = *grid.page.details.read() == Answer::Waiting;
    let columns = grid.columns.read();
    if is_waiting {
        return rsx! { Loading {} };
    }
    if columns.is_empty() {
        return rsx! { div { class: "message", {words.tr("No episodes to show yet")} } };
    }
    let grades = grid.grades.read();
    let is_empty =
        (grid.whole)() && !(grid.offers)() && grades.came().is_some_and(Grades::is_empty);
    rsx! {
        if is_empty {
            p { class: "dim title-no-grades", {words.tr("No ratings yet")} }
        }
        div { class: "title-grid", Table { columns: columns.clone(), grades: grades.came().cloned().unwrap_or_default() } }
    }
}

/// The table itself: the seasons' numbers over it and the episodes' beside it stay in sight while it scrolls. A row is
/// an episode's place in its season: some catalogs number a season on from the one before.
#[component]
fn Table(columns: Vec<Column>, grades: Grades) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let page = use_this_page();
    let user = use_context::<Account>().user();
    let style = user.as_ref().map(EpisodeStyle::of).unwrap_or_default();
    let letter = season_letter(words.lang());
    let rows = columns.iter().map(|column| column.episodes.len()).max();
    let open = use_callback(move |(season, episode): (i32, i32)| {
        nav.go(Screen::Episode {
            title: Box::new(page.as_opening()),
            season,
            episode,
        });
    });
    let cell = |episode: &Rc<Episode>| {
        let at = spot(episode);
        let label = format!(
            "{} · {}",
            style.write(at.0, at.1, words.lang()),
            episode.name
        );
        rsx! { Cell { label, grade: grades.get(&at).copied(), onopen: move |()| open.call(at) } }
    };
    rsx! {
        table {
            thead {
                tr {
                    td {}
                    for column in &columns {
                        th { key: "{column.season}", scope: "col", title: column.name.clone(), "{letter}{column.season}" }
                    }
                }
            }
            tbody {
                for row in 0..rows.unwrap_or(0) {
                    tr { key: "{row}",
                        th { scope: "row", "{EPISODE_LETTER}{row + 1}" }
                        for column in &columns {
                            td { key: "{column.season}",
                                match column.episodes.get(row) {
                                    Some(Some(episode)) => cell(episode),
                                    Some(None) => rsx! { i { class: "title-cell" } },
                                    None => rsx! {},
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

/// An episode: its grade on its colour, or an empty cell. A press opens its page.
#[component]
fn Cell(label: String, grade: Option<i32>, onopen: EventHandler) -> Element {
    let grade = grade.map(|grade| grade.clamp(1, 100));
    let class = grade.map_or_else(
        || "title-cell".to_owned(),
        |grade| format!("title-cell grade-{}", grade_band(grade)),
    );
    let said = grade.map_or_else(|| label.clone(), |grade| format!("{label}: {grade}"));
    rsx! {
        button { class, r#type: "button", title: label, aria_label: said, onclick: move |_| onopen.call(()),
            if let Some(grade) = grade {
                "{grade}"
            }
        }
    }
}
