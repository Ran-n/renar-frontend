/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 09:27:31.803398
+ Revised: 	2026/12/28 09:27:31.803398
*/

//! The questions a mark leads to, which nobody asked for: they never take the place of a dialog that is open.

use std::rc::Rc;

use dioxus::prelude::*;
use renar_model_api::Episode;
use renar_ui_shared::testing::{live, settle, use_app};
use renar_ui_shared::{Dialog, Opening};

use super::super::{Answer, Page, use_page};
use super::{Slow, entry, known, seen};
use crate::asks::Ask;
use crate::history::Spot;

/// What is asked once the episode at `spot` of a reader who watched `watched` is pressed, with `open` on top by then.
async fn offered_after(watched: &[Spot], spot: Spot, open: Option<Ask>) -> Option<Ask> {
    let (mut dom, page) = known(&Slow::default()).await;
    let done = dom.in_scope(ScopeId::APP, || {
        let (mut history, mut seasons) = (page.history, page.seasons);
        history.set(seen(watched));
        let episode = |episode| Episode {
            season: 1,
            episode,
            ..Episode::default()
        };
        let episodes: Vec<_> = (1..=3).map(|number| Rc::new(episode(number))).collect();
        seasons.write().insert(1, Answer::Came(Rc::new(episodes)));
        let mut done = Signal::new(false);
        page.run(async move {
            page.check(Rc::new(episode(spot.1))).await;
            done.set(true);
        });
        if let Some(open) = open {
            page.open(open);
        }
        done
    });
    live(&mut dom, |dom| dom.in_scope(ScopeId::APP, || *done.peek())).await;
    dom.in_scope(ScopeId::APP, || page.ask.peek().clone())
}

/// What the reader had opened while the mark was on its way was closed for the question.
#[tokio::test]
async fn the_question_about_other_episodes_never_takes_a_dialog_s_place() {
    let earlier = offered_after(&[], (1, 2), None).await;
    assert_eq!(earlier, Some(Ask::Earlier(vec![(1, vec![1])])));
    let kept = offered_after(&[], (1, 2), Some(Ask::List)).await;
    assert_eq!(kept, Some(Ask::List));
    let watched = [(1, 1), (1, 2)];
    let later = offered_after(&watched, (1, 1), None).await;
    assert_eq!(later, Some(Ask::Later(vec![(1, vec![2])])));
    let kept = offered_after(&watched, (1, 1), Some(Ask::List)).await;
    assert_eq!(kept, Some(Ask::List));
}

/// The ratings' dialogs, and others that aren't the page's own.
#[test]
fn the_question_about_other_episodes_leaves_the_dialogs_of_other_parts_alone() {
    fn app() -> Element {
        use_app();
        let page = use_page(&Opening::from(entry()), None);
        use_context_provider(|| page);
        let shown = use_context_provider(|| Signal::new(true));
        rsx! {
            if shown() {
                Dialog { title: "Rate", onclose: |()| {}, actions: rsx! {} }
            }
        }
    }
    let mut dom = VirtualDom::new(app);
    dom.rebuild_in_place();
    settle(&mut dom);
    let offered = |dom: &VirtualDom| {
        dom.in_scope(ScopeId::APP, || {
            let page = consume_context::<Page>();
            page.offer(Ask::Later(vec![(1, vec![2])]));
            page.ask.peek().is_some()
        })
    };
    assert!(!offered(&dom));
    dom.in_scope(ScopeId::APP, || {
        consume_context::<Signal<bool>>().set(false);
    });
    settle(&mut dom);
    assert!(offered(&dom));
}
