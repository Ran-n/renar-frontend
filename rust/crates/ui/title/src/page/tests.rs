/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 20:41:46.815453
+ Revised: 	2026/12/28 16:33:09.469861
*/

//! What each screen of a title loads again when anything may have changed.

use std::rc::Rc;
use std::sync::{Arc, Condvar, Mutex};

use dioxus::prelude::*;
use renar_model_api::{Details, Entry, EntryChange, Episode, Kind};
use renar_platform_api::ApiError;
use renar_ui_shared::testing::{live, serve, settle, use_app, use_app_on};
use renar_ui_shared::{Change, Changes, Opening, use_changes, written};
use serde_json::{Value, json};

use super::{Answer, Loads, Page, use_page};
use crate::history::{History, Mark, Spot};

mod offers;

#[component]
fn Series(loads: Loads) -> Element {
    let series = Opening {
        kind: Kind::TvShow,
        title_id: Some(1),
        name: "Winter Meridian".into(),
        poster: None,
        entry: None,
        isbn: None,
    };
    let page = use_page(&series, None);
    let mut seen = use_context::<Signal<Option<Page>>>();
    use_hook(|| {
        seen.set(Some(page));
        match loads {
            Loads::Page => page.load(),
            Loads::Episode => page.load_episode(),
            Loads::Whole => page.load_whole(),
        }
    });
    rsx! {}
}

/// The seasons asked for once a screen that began with `loads` has loaded again.
fn seasons_after_a_change(loads: Loads) -> Vec<i32> {
    fn app(loads: Loads) -> Element {
        use_app();
        use_context_provider(|| Signal::new(None::<Page>));
        rsx! { Series { loads } }
    }
    let mut dom = VirtualDom::new_with_props(app, loads);
    dom.rebuild_in_place();
    settle(&mut dom);
    dom.in_scope(ScopeId::APP, || {
        consume_context::<Changes>().note(Change::Everything);
    });
    settle(&mut dom);
    dom.in_scope(ScopeId::APP, || {
        let seen = consume_context::<Signal<Option<Page>>>();
        let page = seen.peek().expect("the page was drawn");
        assert_eq!(*page.load.peek(), 2, "it loaded again");
        page.seasons.peek().keys().copied().collect()
    })
}

/// The grid asks for the seasons the catalog names, which are none here. A page guesses the first one.
#[test]
fn a_change_loads_again_what_the_screen_began_with() {
    assert_eq!(seasons_after_a_change(Loads::Page), [1]);
    assert_eq!(seasons_after_a_change(Loads::Whole), [0; 0]);
}

/// A series' page that has loaded, and failed at all of it.
fn series() -> (VirtualDom, Page) {
    fn app() -> Element {
        use_app();
        use_context_provider(|| Signal::new(None::<Page>));
        rsx! { Series { loads: Loads::Page } }
    }
    let mut dom = VirtualDom::new(app);
    dom.rebuild_in_place();
    settle(&mut dom);
    let page = dom.in_scope(ScopeId::APP, || {
        let seen = consume_context::<Signal<Option<Page>>>();
        seen.peek().expect("the page was drawn")
    });
    (dom, page)
}

/// Does `act` to the page and waits. How many times a season was asked for meanwhile.
fn asked_after(dom: &mut VirtualDom, page: &Page, act: impl FnOnce()) -> u32 {
    let count = |dom: &VirtualDom| dom.in_scope(ScopeId::APP, || page.stale.peek().count());
    let before = count(dom);
    dom.in_scope(ScopeId::APP, act);
    settle(dom);
    count(dom) - before
}

/// They kept the names of the language before, and never had a new episode.
#[test]
fn seasons_that_are_here_are_asked_for_again_when_anything_may_have_changed() {
    let (mut dom, page) = series();
    dom.in_scope(ScopeId::APP, || {
        let (mut seasons, mut season) = (page.seasons, page.season);
        for number in [1, 2] {
            seasons.write().insert(number, Answer::Came(Rc::default()));
        }
        season.set(Some(1));
    });
    let open = |season| move || page.open_season(season);
    assert_eq!(asked_after(&mut dom, &page, open(2)), 0, "it is here");
    let change = || consume_context::<Changes>().note(Change::Everything);
    assert_eq!(asked_after(&mut dom, &page, change), 1, "the open one");
    assert_eq!(asked_after(&mut dom, &page, open(1)), 1, "once opened");
    dom.in_scope(ScopeId::APP, || {
        assert!(page.episodes_of(1).is_some() && page.episodes_of(2).is_some());
    });
}

/// The error took the place of the status, the dates and the rest.
#[test]
fn a_reload_that_fails_leaves_the_reader_s_controls() {
    let (mut dom, page) = series();
    let problem = |dom: &VirtualDom| dom.in_scope(ScopeId::APP, || page.problem.peek().is_some());
    assert!(problem(&dom), "nothing is known yet");
    dom.in_scope(ScopeId::APP, || {
        let mut settled = page.settled;
        settled.set(true);
        page.load();
    });
    settle(&mut dom);
    assert!(!problem(&dom));
}

fn entry() -> Entry {
    serde_json::from_value(entry_text()).expect("an entry")
}

fn entry_text() -> Value {
    json!({
        "id": 7, "media_type": "tv_show", "title": "Winter Meridian", "display_title": "Winter Meridian", "title_id": 1,
        "status": "want_to_watch", "episodes_watched": 0, "is_favorite": false, "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-01T00:00:00Z", "authors": [], "genres": [], "pages_read": 0,
    })
}

/// What the catalog knows of the series: two seasons.
fn details() -> Answer<Rc<Details>> {
    let season = |number| json!({ "season": number, "name": "Season", "episode_count": 2 });
    let details = json!({
        "id": 1, "type": "series", "title": "Winter Meridian", "seasons": [season(1), season(2)],
    });
    let details: Details = serde_json::from_value(details).expect("details");
    Answer::Came(Rc::new(details))
}

/// What a reader who watched the episodes at `spots` did.
fn seen(spots: &[Spot]) -> Answer<History> {
    let mut history = History::default();
    let lots: Vec<_> = spots.iter().map(|spot| (spot.0, vec![spot.1])).collect();
    history.mark(&lots, Mark::Watched);
    Answer::Came(history)
}

/// The catalog answered after the reader had added the series: the episodes never came, only the wheel.
#[test]
fn a_series_added_before_its_seasons_are_known_opens_one() {
    let (mut dom, page) = series();
    dom.in_scope(ScopeId::APP, || {
        let (mut history, mut known) = (page.history, page.details);
        history.set(Answer::Waiting);
        known.set(details());
        assert_eq!(*page.season.peek(), None);
        consume_context::<Changes>().note(Change::Entry(Box::new(entry())));
    });
    settle(&mut dom);
    assert_eq!(dom.in_scope(ScopeId::APP, || *page.season.peek()), Some(1));
}

/// A series' page whose seasons came, and which couldn't find out whether the reader has it.
fn series_nobody_knows_the_reader_s_part_of() -> (VirtualDom, Page) {
    let (mut dom, page) = series();
    dom.in_scope(ScopeId::APP, || {
        let mut known = page.details;
        known.set(details());
        page.show_answer(Err(ApiError::Unreachable), None);
    });
    settle(&mut dom);
    (dom, page)
}

/// The wheel turned under the error for as long as the page was open.
#[test]
fn a_series_shows_its_episodes_when_only_the_reader_s_part_failed() {
    let (dom, page) = series_nobody_knows_the_reader_s_part_of();
    assert_eq!(dom.in_scope(ScopeId::APP, || *page.season.peek()), Some(1));
    let (dom, page) = series(); // the other way round: the error was there first
    dom.in_scope(ScopeId::APP, || {
        let mut known = page.details;
        known.set(details());
        page.pick_season();
        assert_eq!(*page.season.peek(), Some(1));
    });
}

#[test]
fn a_season_opened_for_want_of_better_gives_way_to_the_reader_s_and_one_they_chose_stays() {
    for (chosen, opens) in [(None, 2), (Some(1), 1)] {
        let (mut dom, page) = series_nobody_knows_the_reader_s_part_of();
        dom.in_scope(ScopeId::APP, || {
            if let Some(chosen) = chosen {
                page.open_season(chosen);
            }
            let (mut problem, mut history) = (page.problem, page.history);
            problem.set(None); // "Try again"
            page.show_answer(Ok(Some(entry())), None);
            history.set(seen(&[(2, 1)]));
            page.pick_season();
        });
        settle(&mut dom);
        let open = dom.in_scope(ScopeId::APP, || *page.season.peek());
        assert_eq!(open, Some(opens), "{chosen:?}");
    }
}

/// The error stayed in place of the status and the progress, though another screen had told where the reader is.
#[test]
fn an_entry_another_screen_tells_of_takes_the_place_of_the_error() {
    let (mut dom, page) = series();
    dom.in_scope(ScopeId::APP, || {
        assert!(page.problem.peek().is_some());
        consume_context::<Changes>().note(Change::Entry(Box::new(entry())));
    });
    settle(&mut dom);
    dom.in_scope(ScopeId::APP, || {
        assert!(page.problem.peek().is_none() && page.entry.peek().is_some());
    });
}

/// The server was asked before the reader added it, and answers afterwards.
#[test]
fn an_answer_from_before_the_title_was_added_doesn_t_take_it_away() {
    let (mut dom, page) = series();
    dom.in_scope(ScopeId::APP, || {
        let mut held = page.entry;
        held.set(Some(entry()));
        page.show_answer(Ok(None), None);
    });
    settle(&mut dom);
    assert!(dom.in_scope(ScopeId::APP, || page.entry.peek().is_some()));
}

/// What the catalog has beside the series.
#[derive(Default)]
struct Catalog {
    /// Whether the book the series comes from is in the library.
    has_book: bool,
    /// How often it was asked about the series.
    details: u32,
}

/// What the server has of the entry, and how often it was asked for its parts.
#[derive(Default)]
struct Kept {
    is_favorite: bool,
    is_watched: bool,
    catalog: Catalog,
    /// How the requests begin that are answered as if the entry were gone.
    missing: Option<&'static str>,
    entries: u32,
    histories: u32,
    /// Which answer waits until the test lets it go.
    held: u32,
    lets_go: bool,
}

impl Kept {
    fn entry(&self) -> Value {
        let mut entry = entry_text();
        entry["is_favorite"] = json!(self.is_favorite);
        entry
    }
}

/// A server one of whose answers, as the entry was before any write, comes only when the test lets it go.
#[derive(Clone, Default)]
struct Slow(Arc<(Mutex<Kept>, Condvar)>);

/// The numbers of a series with this many episodes `watched`.
fn summary(watched: i32) -> Value {
    json!({
        "rated_episodes": 0, "rewatch_count": 0, "item_status": "watching",
        "item_episodes_watched": watched,
    })
}

impl Slow {
    fn holding_the_first() -> Self {
        let slow = Self::default();
        slow.change(|kept| kept.held = 1);
        slow
    }

    fn change<T>(&self, change: impl FnOnce(&mut Kept) -> T) -> T {
        let changed = change(&mut self.0.0.lock().expect("whole"));
        self.0.1.notify_all();
        changed
    }

    /// Holds up the answer when it is the one to wait, until the test lets it go.
    fn hold(&self, number: u32) {
        let kept = self.0.0.lock().expect("whole");
        if number == kept.held {
            let waiting = self.0.1.wait_while(kept, |kept| !kept.lets_go);
            drop(waiting.expect("whole"));
        }
    }

    /// What the catalog says of the series: only which book it comes from.
    fn about(&self, asked: &str) -> (u16, String) {
        self.change(|kept| match asked {
            asked if asked.contains("/adaptations") => {
                let book = json!([{
                    "id": 5, "type": "book", "title": "Winter Meridian", "match": "direct",
                    "in_library": kept.catalog.has_book,
                }]);
                (200, book.to_string())
            }
            asked if asked.starts_with("GET /catalog/1?") => {
                kept.catalog.details += 1;
                (503, "{}".into())
            }
            _ => (404, "{}".into()),
        })
    }

    fn answer(&self, asked: &str) -> (u16, String) {
        let missing = self.change(|kept| kept.missing);
        if missing.is_some_and(|start| asked.starts_with(start)) {
            return (404, "{}".into());
        }
        let body = match asked {
            "GET /media/7" => {
                let (body, number) = self.change(|kept| {
                    kept.entries += 1;
                    (kept.entry(), kept.entries)
                });
                self.hold(number);
                body
            }
            "GET /media/7/episodes" => {
                let (watched, number) = self.change(|kept| {
                    kept.histories += 1;
                    (kept.is_watched, kept.histories)
                });
                self.hold(number);
                let mut body = summary(i32::from(watched));
                let one = json!({ "season": 1, "episode": 1, "rewatch_count": 0 });
                body["watched"] = if watched { json!([one]) } else { json!([]) };
                body
            }
            "PATCH /media/7" => self.change(|kept| {
                kept.is_favorite = true;
                kept.entry()
            }),
            asked if asked.starts_with("PUT /media/7/episodes/1/") => {
                self.change(|kept| kept.is_watched = true);
                summary(1)
            }
            asked if asked.starts_with("GET /catalog/1") => return self.about(asked),
            _ => return (404, "{}".into()),
        };
        (200, body.to_string())
    }
}

#[component]
fn Known(server: String) -> Element {
    use_app_on(&server);
    let series = Opening::from(entry());
    let page = use_page(&series, None);
    let mut is_loaded = use_signal(|| false);
    use_hook(|| {
        page.run(async move {
            page.load_entry(0).await;
            is_loaded.set(true);
        });
    });
    use_context_provider(|| Shown { page, is_loaded });
    let mut heard = use_context_provider(|| Heard(Signal::new(false))).0;
    use_changes(move |change| {
        if change == Change::Removed(0) {
            heard.set(true);
        }
    });
    rsx! {}
}

/// Whether every screen has heard of both writes.
#[derive(Clone, Copy)]
struct Heard(Signal<bool>);

#[derive(Clone, Copy)]
struct Shown {
    page: Page,
    is_loaded: Signal<bool>,
}

/// The heart and the check went back to what they were, for as long as the page was open.
#[tokio::test]
async fn an_answer_from_before_a_write_doesn_t_undo_it() {
    let slow = Slow::holding_the_first();
    let kept = slow.clone();
    let server = serve(move |asked| slow.answer(asked));
    let mut dom = VirtualDom::new_with_props(Known, KnownProps { server });
    dom.rebuild_in_place();
    let Shown { page, is_loaded } = dom.in_scope(ScopeId::APP, consume_context::<Shown>);
    let both_asked = |_: &VirtualDom| kept.change(|kept| kept.entries == 1 && kept.histories == 1);
    live(&mut dom, both_asked).await;
    dom.in_scope(ScopeId::APP, || {
        let heart = EntryChange {
            is_favorite: Some(Some(true)),
            ..EntryChange::default()
        };
        let first = Episode {
            season: 1,
            episode: 1,
            ..Episode::default()
        };
        page.run(async move {
            page.change_entry(heart).await;
            page.check(Rc::new(first)).await;
            written(7).await;
            consume_context::<Changes>().note(Change::Removed(0)); // the test waits for it
        });
    });
    let is_written =
        |dom: &VirtualDom| dom.in_scope(ScopeId::APP, || *consume_context::<Heard>().0.peek());
    live(&mut dom, is_written).await;
    kept.change(|kept| kept.lets_go = true);
    live(&mut dom, |dom| {
        dom.in_scope(ScopeId::APP, || *is_loaded.peek())
    })
    .await;
    dom.in_scope(ScopeId::APP, || {
        let entry = page.entry.peek();
        assert!(entry.as_ref().is_some_and(|entry| entry.is_favorite));
        let history = page.history.peek();
        let history = history.came().expect("what was watched");
        assert!(history.watched.contains_key(&(1, 1)));
    });
}

/// The page of an entry that has loaded from `slow`.
async fn known(slow: &Slow) -> (VirtualDom, Page) {
    let answers = slow.clone();
    let server = serve(move |asked| answers.answer(asked));
    let mut dom = VirtualDom::new_with_props(Known, KnownProps { server });
    dom.rebuild_in_place();
    let Shown { page, is_loaded } = dom.in_scope(ScopeId::APP, consume_context::<Shown>);
    live(&mut dom, |dom| {
        dom.in_scope(ScopeId::APP, || *is_loaded.peek())
    })
    .await;
    (dom, page)
}

/// A write that fails because the entry is gone tells nobody to read it again.
#[tokio::test]
async fn what_was_watched_is_read_again_after_a_write_that_failed_meanwhile() {
    let slow = Slow::default();
    let (mut dom, page) = known(&slow).await;
    let asked = slow.change(|kept| {
        (kept.missing, kept.held) = (Some("PATCH"), kept.histories + 1);
        kept.held
    });
    dom.in_scope(ScopeId::APP, || page.run(page.read_again()));
    live(&mut dom, |_| slow.change(|kept| kept.histories == asked)).await;
    let failed = dom.in_scope(ScopeId::APP, || {
        let failed = Signal::new(false);
        page.run(async move {
            let mut failed = failed;
            page.change_entry(EntryChange::default()).await;
            failed.set(true);
        });
        failed
    });
    live(&mut dom, |dom| {
        dom.in_scope(ScopeId::APP, || *failed.peek())
    })
    .await;
    slow.change(|kept| (kept.is_watched, kept.lets_go) = (true, true));
    live(&mut dom, |dom| {
        dom.in_scope(ScopeId::APP, || page.watch_of((1, 1)).is_some())
    })
    .await;
}

/// It said that what was watched couldn't be loaded, over a title that isn't there.
#[tokio::test]
async fn a_title_another_device_removed_can_be_added_again() {
    let slow = Slow::default();
    let (mut dom, page) = known(&slow).await;
    slow.change(|kept| kept.missing = Some(""));
    dom.in_scope(ScopeId::APP, || page.run(page.read_again()));
    live(&mut dom, |dom| {
        dom.in_scope(ScopeId::APP, || page.entry.peek().is_none())
    })
    .await;
}

/// "In your library" on the book it is based on stayed as it was when the page was opened.
#[tokio::test]
async fn a_linked_title_says_whether_it_is_in_the_library_now() {
    let slow = Slow::default();
    let (mut dom, page) = known(&slow).await;
    slow.change(|kept| kept.catalog.has_book = true);
    let own = |dom: &VirtualDom| {
        let read = || page.links.peek().first().map(|link| link.in_library);
        dom.in_scope(ScopeId::APP, read)
    };
    dom.in_scope(ScopeId::APP, || page.run(page.load_links(0)));
    live(&mut dom, |dom| own(dom) == Some(true)).await;
    slow.change(|kept| kept.catalog.has_book = false);
    let note = |change| move || consume_context::<Changes>().note(change);
    dom.in_scope(ScopeId::APP, note(Change::Removed(9)));
    live(&mut dom, |dom| own(dom) == Some(false)).await;
    let mut book = entry_text();
    (book["id"], book["title_id"], book["media_type"]) = (json!(9), json!(5), json!("book"));
    let book: Entry = serde_json::from_value(book).expect("an entry");
    dom.in_scope(ScopeId::APP, note(Change::Entry(Box::new(book))));
    live(&mut dom, |dom| own(dom) == Some(true)).await;
}

/// The bar kept the series' name in the language before, once a swipe or a mark had asked for the seasons.
#[tokio::test]
async fn an_episode_s_page_asks_again_for_the_details_it_has_and_only_then() {
    let slow = Slow::default();
    let (mut dom, page) = known(&slow).await;
    for (known, asked) in [(Answer::Waiting, 0), (details(), 1)] {
        let entries = slow.change(|kept| kept.entries);
        dom.in_scope(ScopeId::APP, || {
            let mut shown = page.details;
            shown.set(known);
            page.load_episode();
        });
        live(&mut dom, |_| {
            slow.change(|kept| kept.entries > entries && kept.catalog.details >= asked)
        })
        .await;
        settle(&mut dom);
        assert_eq!(slow.change(|kept| kept.catalog.details), asked);
    }
}
