/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 20:41:46.815453
+ Revised: 	2026/12/28 04:18:26.818091
*/

//! What each screen of a title loads again when anything may have changed.

use std::rc::Rc;

use dioxus::prelude::*;
use renar_model_api::{Details, Entry, Kind};
use renar_ui_shared::testing::{settle, use_app};
use renar_ui_shared::{Change, Changes, Opening};
use serde_json::json;

use super::{Answer, Loads, Page, use_page};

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
    let entry = json!({
        "id": 7, "media_type": "tv_show", "title": "Winter Meridian", "display_title": "Winter Meridian", "title_id": 1,
        "status": "want_to_watch", "episodes_watched": 0, "is_favorite": false, "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-01T00:00:00Z", "authors": [], "genres": [], "pages_read": 0,
    });
    serde_json::from_value(entry).expect("an entry")
}

/// The catalog answered after the reader had added the series: the episodes never came, only the wheel.
#[test]
fn a_series_added_before_its_seasons_are_known_opens_one() {
    let (mut dom, page) = series();
    let details = json!({
        "id": 1, "type": "series", "title": "Winter Meridian",
        "seasons": [{ "season": 1, "name": "Season 1", "episode_count": 2 }],
    });
    let details: Details = serde_json::from_value(details).expect("details");
    dom.in_scope(ScopeId::APP, || {
        let (mut history, mut known) = (page.history, page.details);
        history.set(Answer::Waiting);
        known.set(Answer::Came(Rc::new(details)));
        assert_eq!(*page.season.peek(), None);
        consume_context::<Changes>().note(Change::Entry(Box::new(entry())));
    });
    settle(&mut dom);
    assert_eq!(dom.in_scope(ScopeId::APP, || *page.season.peek()), Some(1));
}

/// The server was asked before the reader added it, and answers afterwards.
#[test]
fn an_answer_from_before_the_title_was_added_doesn_t_take_it_away() {
    let (mut dom, page) = series();
    dom.in_scope(ScopeId::APP, || {
        let mut held = page.entry;
        held.set(Some(entry()));
        page.run(page.show_answer(Ok(None), None));
    });
    settle(&mut dom);
    assert!(dom.in_scope(ScopeId::APP, || page.entry.peek().is_some()));
}
