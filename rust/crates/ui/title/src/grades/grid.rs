/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 05:31:36.282098
+ Revised: 	2026/12/28 12:19:21.560611
*/

//! What the grid of a series' grades knows: its columns, whose grades it shows, and what is still on its way.

use std::collections::BTreeMap;
use std::rc::Rc;

use dioxus::prelude::*;
use renar_model_api::{Episode, Season};
use renar_platform_settings::Settings;
use renar_ui_shared::Account;

use super::source::{From, Grades, Known, META, SOURCES, Source, offers_meta, picked};
use crate::history::Spot;
use crate::marks::spot;
use crate::page::{Answer, EpisodeList, Page};

/// A season, going down the grid.
#[derive(Debug, Clone, PartialEq)]
pub struct Column {
    pub season: i32,
    pub name: String,
    /// Its episodes in order; `None` for one the catalog counts that hasn't come yet.
    pub episodes: Vec<Option<Rc<Episode>>>,
}

/// The columns of `seasons`: whole for those in `loaded`, and as long as the catalog says for the others. A season
/// without episodes has none.
pub fn columns(seasons: &[Season], loaded: &BTreeMap<i32, Answer<EpisodeList>>) -> Vec<Column> {
    let column = |season: &Season| {
        let episodes = match loaded.get(&season.season) {
            Some(Answer::Came(episodes)) => {
                let mut episodes: Vec<_> = episodes.iter().cloned().collect();
                episodes.sort_by_key(|episode| episode.episode);
                episodes.into_iter().map(Some).collect()
            }
            Some(Answer::Nothing) => Vec::new(), // the catalog counts a season it knows nothing of
            _ => vec![None; usize::try_from(season.episode_count).unwrap_or(0)],
        };
        Column {
            season: season.season,
            name: season.name.clone(),
            episodes,
        }
    };
    let columns = seasons.iter().map(column);
    columns
        .filter(|column| !column.episodes.is_empty())
        .collect()
}

/// Whether episodes are missing that trying again may bring. A season the catalog has nothing on isn't that.
fn lacks_episodes(seasons: &BTreeMap<i32, Answer<EpisodeList>>) -> bool {
    seasons.values().any(|answer| *answer == Answer::Failed)
}

/// Which answer about a source's grades is the newest: two loads can answer the other way round.
#[derive(Default)]
struct Order {
    /// The number of the last load.
    asked: u32,
    /// The load each source's grades came with.
    taken: BTreeMap<&'static str, u32>,
}

/// The grid's state, shared with everything on its screen.
#[derive(Clone, Copy, PartialEq)]
pub struct Grid {
    pub page: Page,
    /// The key of the source the reader picked.
    pick: Signal<String>,
    asked: Signal<BTreeMap<&'static str, Answer<Grades>>>,
    order: CopyValue<Order>,
    pub columns: Memo<Vec<Column>>,
    pub grades: Memo<Answer<Grades>>,
    /// Whether every season and the grades are there.
    pub whole: Memo<bool>,
    pub offers: Memo<bool>,
}

/// Where the reader's pick is kept, for every series: each reader of a shared device has their own.
fn key() -> String {
    let reader = consume_context::<Account>().now().map(|user| user.id);
    let source = "renar.title.grade_source";
    reader.map_or_else(|| source.to_owned(), |reader| format!("{source}.{reader}"))
}

/// The key of the source the reader picked last, or nothing.
pub fn kept() -> String {
    let saved = consume_context::<Settings>().get::<String>(&key());
    saved.unwrap_or_default()
}

/// The state of the grid of the series `page` is about, provided to everything on its screen.
pub fn use_grid(page: &Page) -> Grid {
    let page = *page;
    let pick = use_signal(kept);
    let asked = use_signal(BTreeMap::new);
    let order = use_hook(|| CopyValue::new(Order::default()));
    let grades = use_memo(move || {
        let source = picked(&pick.read(), entry_of(&page));
        known(&page, asked, source)
    });
    let columns = use_memo(move || {
        let details = page.details.read();
        let seasons = details
            .came()
            .and_then(|details| details.seasons.as_deref());
        columns(seasons.unwrap_or_default(), &page.seasons.read())
    });
    let whole = use_memo(move || {
        let columns = columns.read();
        let mut episodes = columns.iter().flat_map(|column| &column.episodes);
        !columns.is_empty() && episodes.all(Option::is_some) && grades.read().came().is_some()
    });
    let offers = use_memo(move || {
        let meta = known(&page, asked, picked(META, None));
        let grades = grades.read();
        let (Some(shown), Some(meta)) = (grades.came(), meta.came()) else {
            return false;
        };
        whole() && offers_meta(&spots(&columns.read()), shown, meta)
    });
    use_context_provider(|| Grid {
        page,
        pick,
        asked,
        order,
        columns,
        grades,
        whole,
        offers,
    })
}

/// The id of the reader's entry; the caller is redrawn when it changes.
pub fn entry_of(page: &Page) -> Option<i64> {
    page.entry.read().as_ref().map(|entry| entry.id)
}

fn known(
    page: &Page,
    asked: Signal<BTreeMap<&'static str, Answer<Grades>>>,
    source: &Source,
) -> Answer<Grades> {
    let (seasons, history, asked) = (page.seasons.read(), page.history.read(), asked.read());
    let known = Known {
        seasons: &seasons,
        history: &history,
        asked: &asked,
    };
    known.grades(source, &SOURCES)
}

fn spots(columns: &[Column]) -> Vec<Spot> {
    let episodes = columns.iter().flat_map(|column| &column.episodes);
    episodes.flatten().map(|episode| spot(episode)).collect()
}

impl Grid {
    /// Whose grades are shown; the caller is redrawn when it changes.
    pub fn source(self) -> &'static Source {
        picked(&self.pick.read(), entry_of(&self.page))
    }

    /// Shows the grades of the source kept under `source`, here and in every series opened after this one.
    pub fn show(mut self, source: &'static str) {
        self.pick.set(source.to_owned());
        consume_context::<Settings>().set(&key(), &source);
    }

    /// Whether something the grid needs couldn't be loaded, and what the reader is told.
    pub fn problem(self) -> Option<&'static str> {
        let no_seasons = matches!(*self.page.details.read(), Answer::Failed | Answer::Nothing);
        if no_seasons || lacks_episodes(&self.page.seasons.read()) {
            return Some("Could not load episodes");
        }
        let no_grades = matches!(*self.grades.read(), Answer::Failed | Answer::Nothing);
        no_grades.then_some("Could not load episode grades")
    }

    /// Loads all of it, or what is missing.
    pub fn load(self) {
        self.page.load_whole();
        self.ask();
    }

    /// Asks every source that has a request of its own.
    pub fn ask(mut self) {
        let Some(title) = self.page.title_id() else {
            return;
        };
        let number = self.order.peek().asked + 1;
        self.order.write().asked = number;
        for source in &SOURCES {
            let From::Server(ask) = source.from else {
                continue;
            };
            let answer = ask(title);
            let taken = async move { self.take((source.key, number), answer.await) };
            self.page.run(taken);
        }
    }

    /// Takes over what the source `key` answered to the load `number`. What came before stays when the new answer has no
    /// grades, or when it was asked for later.
    fn take(mut self, (key, number): (&'static str, u32), answer: Option<Answer<Grades>>) {
        let Some(answer) = answer else { return };
        let newest = self.order.peek().taken.get(key).copied();
        if newest.is_some_and(|newest| newest > number) {
            return;
        }
        if answer.came().is_some() {
            self.order.write().taken.insert(key, number);
        }
        let is_news = {
            let asked = self.asked.peek();
            let before = asked.get(key);
            let stays = answer.came().is_none() && before.and_then(Answer::came).is_some();
            !stays && before != Some(&answer)
        };
        if is_news {
            self.asked.write().insert(key, answer);
        }
    }
}

#[cfg(test)]
mod tests {
    use std::collections::BTreeMap;
    use std::rc::Rc;

    use dioxus::prelude::*;
    use renar_model_api::{Episode, Kind, Season};
    use renar_platform_settings::Settings;
    use renar_ui_shared::Opening;
    use renar_ui_shared::testing::use_app;

    use super::{Grid, columns, lacks_episodes, use_grid};
    use crate::page::{Answer, use_page};

    /// Trying again quickly could end with the grades of the first try.
    #[test]
    fn grades_asked_for_before_the_ones_that_came_are_dropped() {
        fn app() -> Element {
            use_app();
            use_context_provider(Settings::default);
            let series = Opening {
                kind: Kind::TvShow,
                title_id: Some(1),
                name: "Winter Meridian".into(),
                poster: None,
                entry: None,
                isbn: None,
            };
            use_grid(&use_page(&series, None));
            rsx! {}
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        dom.in_scope(ScopeId::APP, || {
            let grid = consume_context::<Grid>();
            let came = |grade| Some(Answer::Came(BTreeMap::from([((1, 1), grade)])));
            let shown = || grid.asked.peek().get("renar").cloned();
            grid.take(("renar", 1), Some(Answer::Failed));
            grid.take(("renar", 3), came(80));
            grid.take(("renar", 2), came(70));
            assert_eq!(shown(), came(80));
            grid.take(("renar", 4), Some(Answer::Failed));
            assert_eq!(shown(), came(80), "a failure takes nothing away");
            grid.take(("renar", 5), came(90));
            assert_eq!(shown(), came(90));
        });
    }

    #[test]
    fn a_season_the_catalog_has_nothing_on_leaves_the_others_their_grid() {
        let came = Answer::Came(Rc::new(Vec::new()));
        let mut seasons = BTreeMap::from([(1, came), (2, Answer::Nothing)]);
        assert!(!lacks_episodes(&seasons));
        seasons.insert(3, Answer::Failed);
        assert!(lacks_episodes(&seasons));
    }

    #[test]
    fn a_column_has_its_episodes_in_order_or_the_room_for_them() {
        let season = |season, episode_count| Season {
            season,
            episode_count,
            ..Season::default()
        };
        let episode = |episode| {
            Rc::new(Episode {
                season: 1,
                episode,
                ..Episode::default()
            })
        };
        let loaded = BTreeMap::from([
            (1, Answer::Came(Rc::new(vec![episode(63), episode(62)]))),
            (2, Answer::Waiting),
            (4, Answer::Came(Rc::new(Vec::new()))),
            (5, Answer::Nothing),
        ]);
        let seasons = [
            season(1, 9),
            season(2, 3),
            season(3, 0),
            season(4, 5),
            season(5, 6),
        ];
        let columns = columns(&seasons, &loaded);
        let shape: Vec<_> = columns
            .iter()
            .map(|column| {
                let numbers = column.episodes.iter();
                let numbers = numbers.map(|episode| episode.as_ref().map(|one| one.episode));
                (column.season, numbers.collect::<Vec<_>>())
            })
            .collect();
        assert_eq!(
            shape,
            [(1, vec![Some(62), Some(63)]), (2, vec![None; 3])],
            "a season without episodes is left out"
        );
    }
}
