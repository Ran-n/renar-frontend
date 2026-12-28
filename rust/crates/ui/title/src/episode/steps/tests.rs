/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 12:19:22.059507
+ Revised: 	2026/12/28 16:33:09.260161
*/

//! Which way a finger goes, and where that leads.

use std::rc::Rc;

use dioxus::prelude::*;
use renar_model_api::{Episode, Kind};
use renar_ui_shared::Opening;
use renar_ui_shared::testing::{settle, use_app};

use crate::history::Spot;
use crate::page::{Answer, EpisodeList, Page, use_page};

use super::{Beside, Way, beside, season_beside, slides, way};

#[test]
fn a_mouse_selects_text_and_goes_nowhere() {
    assert!(slides("touch") && slides("pen"));
    assert!(!slides("mouse") && !slides(""));
}

#[test]
fn a_fast_drag_to_the_left_goes_on_and_to_the_right_goes_back() {
    assert_eq!(way((-120.0, 10.0), 0.2), Some(Way::Next));
    assert_eq!(way((120.0, -10.0), 0.2), Some(Way::Before));
}

#[test]
fn a_slow_a_steep_or_a_tiny_drag_goes_nowhere() {
    for (moved, seconds) in [
        ((-120.0, 0.0), 1.0),
        ((-120.0, 200.0), 0.1),
        ((-10.0, 0.0), 0.01),
    ] {
        assert_eq!(way(moved, seconds), None, "{moved:?} in {seconds}");
    }
}

#[test]
fn the_episode_beside_follows_the_list_and_not_the_numbers() {
    let season = [1, 2, 4].map(|episode| {
        Rc::new(Episode {
            episode,
            ..Episode::default()
        })
    });
    let beside = |episode, way| beside(&season, episode, way);
    assert_eq!(beside(2, Way::Next), Some(Beside::Episode(4)));
    assert_eq!(beside(4, Way::Before), Some(Beside::Episode(2)));
    assert_eq!(beside(4, Way::Next), Some(Beside::Edge));
    assert_eq!(beside(1, Way::Before), Some(Beside::Edge));
    assert_eq!(beside(9, Way::Next), None);
}

/// After the third season there were no more episodes, in a series whose next one is the fifth.
#[test]
fn the_season_beside_follows_the_catalog_and_not_the_numbers() {
    let known = Some(&[0, 3, 5, 6][..]);
    assert_eq!(season_beside(known, 3, Way::Next), Some(5));
    assert_eq!(season_beside(known, 5, Way::Before), Some(3));
    assert_eq!(season_beside(known, 3, Way::Before), None);
    assert_eq!(season_beside(known, 6, Way::Next), None);
    assert_eq!(season_beside(None, 3, Way::Next), Some(4));
    assert_eq!(season_beside(None, 1, Way::Before), None);
}

fn list(episodes: &[i32]) -> EpisodeList {
    let episode = |&episode| {
        Rc::new(Episode {
            episode,
            ..Episode::default()
        })
    };
    Rc::new(episodes.iter().map(episode).collect())
}

/// The page of 1x02, with the first season as in `first` and the second one here.
fn page_of_the_second(first: Answer<EpisodeList>) -> (VirtualDom, Page) {
    fn app() -> Element {
        use_app();
        let series = Opening {
            kind: Kind::TvShow,
            title_id: Some(1),
            name: "Winter Meridian".into(),
            poster: None,
            entry: None,
            isbn: None,
        };
        use_page(&series, Some((1, 2)));
        rsx! {}
    }
    let mut dom = VirtualDom::new(app);
    dom.rebuild_in_place();
    let page = dom.in_scope(ScopeId::APP, consume_context::<Page>);
    dom.in_scope(ScopeId::APP, || {
        let mut seasons = page.seasons;
        seasons
            .write()
            .extend([(1, first), (2, Answer::Came(list(&[1, 2])))]);
    });
    (dom, page)
}

/// Where a swipe to the next episode leads from there.
fn next_from(first: Answer<EpisodeList>) -> Option<Spot> {
    let (mut dom, page) = page_of_the_second(first);
    dom.in_scope(ScopeId::APP, || page.run(page.step(Way::Next)));
    settle(&mut dom);
    dom.in_scope(ScopeId::APP, || *page.only.peek())
}

/// The season stepped into kept the names of the language before, and never had a new episode.
#[test]
fn a_season_that_may_have_changed_is_asked_for_again_when_stepped_into() {
    for (is_old, asked) in [(false, 0), (true, 1)] {
        let (mut dom, page) = page_of_the_second(Answer::Came(list(&[1, 2])));
        let count = |dom: &VirtualDom| dom.in_scope(ScopeId::APP, || page.stale.peek().count());
        let before = count(&dom);
        dom.in_scope(ScopeId::APP, || {
            if is_old {
                page.outdate_seasons();
            }
            page.run(page.step(Way::Next));
        });
        settle(&mut dom);
        assert_eq!(count(&dom) - before, asked);
        let shown = dom.in_scope(ScopeId::APP, || *page.only.peek());
        assert_eq!(shown, Some((2, 1)), "what is known stays when that fails");
    }
}

/// It went to the next season, over the episodes that hadn't come.
#[test]
fn a_season_that_isn_t_here_is_not_taken_for_its_end() {
    for unknown in [Answer::Waiting, Answer::Failed] {
        assert_eq!(next_from(unknown), Some((1, 2)));
    }
    assert_eq!(next_from(Answer::Came(list(&[1, 2, 3]))), Some((1, 3)));
    assert_eq!(next_from(Answer::Came(list(&[1, 2]))), Some((2, 1)));
}
