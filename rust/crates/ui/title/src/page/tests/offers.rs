/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 09:27:31.803398
+ Revised: 	2026/12/28 14:07:18.812970
*/

//! The questions a mark leads to, which nobody asked for: they never take the place of a dialog that is open.

use std::rc::Rc;
use std::sync::{Arc, Mutex};

use dioxus::prelude::*;
use renar_model_api::Episode;
use renar_ui_shared::testing::{live, serve, settle, use_app};
use renar_ui_shared::{Dialog, Opening};
use serde_json::{Value, json};

use super::super::{Answer, Page, use_page};
use super::{Known, KnownProps, Shown, Slow, entry, entry_text, known, seen, summary};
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

/// What is offered on the page of the second episode of `season`, once it is marked, and what the catalog was asked. It
/// has `seasons`, of two episodes each, or doesn't answer; 2019 was watched whole.
async fn offered_by(seasons: Option<Vec<i32>>, season: i32) -> (Option<Ask>, Vec<String>) {
    let asked = Arc::new(Mutex::new(Vec::new()));
    let catalog = asked.clone();
    let server = serve(move |question| {
        if let Some((_, question)) = question.split_once("/catalog/1") {
            let question = question.split('?').next().unwrap_or_default();
            catalog.lock().expect("whole").push(question.to_owned());
        }
        match of_the_catalog(question, seasons.as_deref()) {
            Some(body) => (200, body.to_string()),
            None => (404, "{}".into()),
        }
    });
    let mut dom = VirtualDom::new_with_props(Known, KnownProps { server });
    dom.rebuild_in_place();
    let Shown { page, is_loaded } = dom.in_scope(ScopeId::APP, consume_context::<Shown>);
    live(&mut dom, |dom| {
        dom.in_scope(ScopeId::APP, || *is_loaded.peek())
    })
    .await;
    let done = dom.in_scope(ScopeId::APP, || {
        let (mut only, mut open, mut done) = (page.only, page.season, Signal::new(false));
        // as an episode's page begins: without its season the page would pick one, and ask for it
        only.set(Some((season, 2)));
        open.set(Some(season));
        page.run(async move {
            page.load_season(season).await;
            let episode = page.episodes_of(season).expect("its episodes")[1].clone();
            page.check(episode).await;
            done.set(true);
        });
        done
    });
    live(&mut dom, |dom| dom.in_scope(ScopeId::APP, || *done.peek())).await;
    let ask = dom.in_scope(ScopeId::APP, || page.ask.peek().clone());
    let asked = asked.lock().expect("whole").clone();
    (ask, asked)
}

fn of_the_catalog(question: &str, seasons: Option<&[i32]>) -> Option<Value> {
    let (_, path) = question.split('?').next()?.split_once(' ')?;
    if let Some(season) = path.strip_prefix("/catalog/1/seasons/") {
        let season: i32 = season.parse().ok()?;
        let episode = |episode| Episode {
            season,
            episode,
            ..Episode::default()
        };
        return serde_json::to_value([episode(1), episode(2)]).ok();
    }
    match path {
        "/catalog/1" => {
            let season = |season: &i32| json!({ "season": season, "name": "", "episode_count": 2 });
            let seasons: Vec<_> = seasons?.iter().map(season).collect();
            Some(
                json!({ "id": 1, "type": "series", "title": entry_text()["title"], "seasons": seasons }),
            )
        }
        "/media/7" => Some(entry_text()),
        "/media/7/episodes" => {
            let mut watched = summary(0);
            watched["completed_seasons"] = json!([2019]);
            Some(watched)
        }
        _ => path.starts_with("/media/7/episodes/").then(|| summary(1)),
    }
}

/// An episode opened from Upcoming asked for the seasons 1 to 2019, and named all of them in a message.
#[tokio::test]
async fn skipped_episodes_are_looked_for_only_in_seasons_the_catalog_has() {
    let (offer, asked) = offered_by(Some(vec![2018, 2019, 2020]), 2020).await;
    let skipped = vec![(2018, vec![1, 2]), (2020, vec![1])];
    assert_eq!(offer, Some(Ask::Earlier(skipped)));
    assert_eq!(asked, ["/seasons/2020", "", "/seasons/2018"]);
}

#[tokio::test]
async fn without_the_catalog_s_seasons_nothing_is_offered_or_asked_for() {
    let (offer, asked) = offered_by(None, 2020).await;
    assert_eq!((offer, asked.len()), (None, 2), "{asked:?}");
}

#[tokio::test]
async fn a_series_with_very_many_seasons_is_not_looked_through() {
    let (offer, asked) = offered_by(Some((1900..=2020).collect()), 2020).await;
    assert_eq!((offer, asked.len()), (None, 2), "{asked:?}");
}
