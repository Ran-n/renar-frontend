/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 05:31:36.323083
+ Revised: 	2026/12/28 08:39:26.340116
*/

//! A series' grades for the share sheet. They are loaded on their own, apart from the page they are asked from: it may
//! be the series' page, which has a season at most, and it may be gone before the sheet.

use std::collections::BTreeMap;
use std::rc::Rc;

use dioxus::prelude::*;
use futures_util::StreamExt;
use futures_util::future::{join, join_all};
use renar_model_api::Season;
use renar_platform_api::Api;
use renar_ui_home::episode_label::{EPISODE_LETTER, season_letter};
use renar_ui_share::wording::grades_grid;
use renar_ui_share::{GradesOf, GridCard, SeriesGrades, Whose};

use super::grid::{Grid, columns, kept};
use super::source::{From, Grades, Known, SOURCES, offered, picked};
use crate::history::History;
use crate::load::AT_ONCE;
use crate::page::{Answer, EpisodeList, Page, words};

impl Grid {
    /// Opens the share sheet on the grid as it is shown.
    pub fn share(self) {
        self.page.share_grades(self.source().key);
    }
}

/// What is known when the sheet opens, and what the rest is asked by.
#[derive(Clone)]
struct Start {
    title: i64,
    entry: Option<i64>,
    /// The seasons, when the page knows them.
    list: Option<Vec<Season>>,
    seasons: BTreeMap<i32, Answer<EpisodeList>>,
    history: Answer<History>,
}

impl Page {
    /// The grades of the series for the share sheet, with the reader's last pick of whose; `None` for one the catalog
    /// doesn't know.
    pub fn grades_to_share(self) -> Option<GradesOf> {
        let details = self.details.peek();
        let list = details.came().and_then(|details| details.seasons.clone());
        if list.as_ref().is_some_and(Vec::is_empty) {
            return None;
        }
        let start = Start {
            title: self.title_id()?,
            entry: self.entry_id(),
            list,
            seasons: self.seasons.peek().clone(),
            history: self.history.peek().clone(),
        };
        let whose = offered(start.entry).map(|source| Whose {
            key: source.key,
            name: source.name,
        });
        Some(GradesOf::new(
            whose.collect(),
            picked(&kept(), start.entry).key,
            move || Box::pin(load(start.clone())),
        ))
    }
}

/// Every season and everyone's grades of it. `None` with any season missing: a grid without it would misrepresent the
/// series.
async fn load(start: Start) -> Option<SeriesGrades> {
    let list = if let Some(list) = start.list {
        list
    } else {
        let api = consume_context::<Api>();
        let details = api.details(start.title, words().lang()).await;
        let answer = Answer::read(details, "a series' seasons")?;
        answer.came()?.seasons.clone()?
    };
    let seasons = seasons(start.title, &list, start.seasons);
    let others = join(asked(start.title), history(start.entry, start.history));
    let (seasons, (asked, history)) = join(seasons, others).await;
    let known = Known {
        seasons: &seasons,
        history: &history,
        asked: &asked,
    };
    drawable(&list, &known, start.entry)
}

/// The episodes of the seasons in `list`, those not in `here` asked for a few at a time.
async fn seasons(
    title: i64,
    list: &[Season],
    here: BTreeMap<i32, Answer<EpisodeList>>,
) -> BTreeMap<i32, Answer<EpisodeList>> {
    let lang = words().lang();
    let missing = list.iter().map(|season| season.season);
    let missing = missing.filter(|season| here.get(season).and_then(Answer::came).is_none());
    let loading = missing.map(|season| async move {
        let episodes = consume_context::<Api>().season(title, season, lang).await;
        let episodes =
            episodes.map(|episodes| Rc::new(episodes.into_iter().map(Rc::new).collect()));
        Some((season, Answer::read(episodes, "a season's episodes")?))
    });
    let came: Vec<_> = futures_util::stream::iter(loading)
        .buffer_unordered(AT_ONCE)
        .collect()
        .await;
    here.into_iter().chain(came.into_iter().flatten()).collect()
}

/// What each source with a request of its own answers.
async fn asked(title: i64) -> BTreeMap<&'static str, Answer<Grades>> {
    let asking = SOURCES.iter().filter_map(|source| match source.from {
        From::Server(ask) => Some(async move { Some((source.key, ask(title).await?)) }),
        _ => None,
    });
    join_all(asking).await.into_iter().flatten().collect()
}

/// The reader's own watches: `here`, or asked for when they aren't.
async fn history(entry: Option<i64>, here: Answer<History>) -> Answer<History> {
    let (None, Some(entry)) = (here.came(), entry) else {
        return here;
    };
    let watched = consume_context::<Api>().watched(entry).await;
    Answer::read(watched.map(History::from), "a series' watches").unwrap_or(here)
}

/// The grid of each source the reader can pick, as far as it came.
fn drawable(list: &[Season], known: &Known, entry: Option<i64>) -> Option<SeriesGrades> {
    let columns = columns(list, known.seasons);
    let whole = columns.iter().flat_map(|column| &column.episodes);
    if columns.is_empty() || !whole.clone().all(Option::is_some) {
        return None;
    }
    let numbered: Vec<_> = columns
        .iter()
        .map(|column| {
            let episodes = column.episodes.iter().flatten();
            let numbers = episodes.map(|episode| episode.episode).collect();
            (column.season, numbers)
        })
        .collect();
    let lang = words().lang();
    let grids = offered(entry).filter_map(|source| {
        let grades = known.grades(source, &SOURCES);
        let card = GridCard {
            kind: Some(lang.tr("TV Show · Episode grades").to_owned()),
            source_label: Some(lang.tr(source.label).to_owned()),
            letters: (season_letter(lang), EPISODE_LETTER),
            ..GridCard::default()
        };
        Some((source.key, (card, grades_grid(&numbered, grades.came()?))))
    });
    Some(grids.collect())
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_model_api::Episode;
    use renar_ui_shared::testing::use_app;

    use super::*;

    /// The sheet tells whose didn't come by their not being there, and shares the others.
    #[test]
    fn the_grades_that_failed_leave_the_others_their_grid() {
        fn app() -> Element {
            use_app();
            rsx! {}
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        let list = [Season {
            season: 1,
            episode_count: 1,
            ..Season::default()
        }];
        let episode = Rc::new(Episode {
            season: 1,
            episode: 1,
            ..Episode::default()
        });
        let known = Known {
            seasons: &BTreeMap::from([(1, Answer::Came(Rc::new(vec![episode])))]),
            history: &Answer::Came(crate::history::History::default()),
            asked: &BTreeMap::from([("renar", Answer::Failed)]),
        };
        let drawn = dom.in_scope(ScopeId::APP, || drawable(&list, &known, Some(7)));
        let whose = drawn.map(|drawn| drawn.into_keys().collect::<Vec<_>>());
        assert_eq!(whose, Some(vec!["own"]), "the mean lacks Renar's too");
    }
}
