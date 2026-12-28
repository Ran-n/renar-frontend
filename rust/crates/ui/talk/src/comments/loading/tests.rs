/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 09:27:31.648014
+ Revised: 	2026/12/28 10:41:42.709726
*/

//! Pages of a discussion whose answers cross.

use std::sync::{Arc, Condvar, Mutex};

use dioxus::prelude::*;
use renar_model_api::Kind;
use renar_platform_api::{Mark, Thread, TitleRef};
use renar_platform_settings::Settings;
use renar_ui_shared::testing::{live, serve, use_app_on};

use super::super::store::{Talk, use_talk};

/// Comments of the discussion.
const ALL: usize = 350;

/// What was asked, as "offset sort", and the question whose answer waits for the test.
#[derive(Default)]
struct Kept {
    asked: Vec<String>,
    held: Option<String>,
    /// The comment that the reader likes.
    liked: Option<usize>,
}

#[derive(Clone, Default)]
struct Slow(Arc<(Mutex<Kept>, Condvar)>);

impl Slow {
    fn change<T>(&self, change: impl FnOnce(&mut Kept) -> T) -> T {
        let changed = change(&mut self.0.0.lock().expect("whole"));
        self.0.1.notify_all();
        changed
    }

    fn answer(&self, asked: &str) -> (u16, String) {
        let (_, query) = asked.split_once('?').unwrap_or_default();
        let part = |name: &str| {
            let mut parts = query.split('&').filter_map(|part| part.split_once('='));
            parts.find(|part| part.0 == name).map(|part| part.1)
        };
        let from: usize = part("offset").map_or(0, |from| from.parse().expect("a number"));
        let is_newest = part("sort") == Some("desc");
        let question = format!("{from} {is_newest}");
        let liked = self.change(|kept| {
            kept.asked.push(question.clone());
            kept.liked
        });
        let kept = self.0.0.lock().expect("whole");
        let is_held = |kept: &mut Kept| kept.held.as_ref() == Some(&question);
        drop(self.0.1.wait_while(kept, is_held).expect("whole"));
        let ids = (from..ALL.min(from + 100)).map(|at| if is_newest { ALL - at } else { at + 1 });
        let rows: Vec<_> = ids
            .map(|id| comment(id, usize::from(liked == Some(id))))
            .collect();
        (200, format!("[{}]", rows.join(",")))
    }
}

fn comment(id: usize, likes: usize) -> String {
    let is_liked = likes > 0;
    format!(
        r#"{{"id": {id}, "text": "Quiet", "created_at": "2026-01-01T00:00:00Z", "likes": {likes}, "dislikes": 0,
        "liked_by_me": {is_liked}, "disliked_by_me": false, "mine": false, "reported_by_me": false, "seen_by_author": false}}"#
    )
}

#[component]
fn Discussion(server: String) -> Element {
    use_app_on(&server);
    use_context_provider(Settings::default);
    let title = TitleRef {
        kind: Kind::Film,
        id: Some(1),
        name: "Winter Meridian".into(),
    };
    let thread = Thread {
        title,
        episode: None,
    };
    let talk = use_talk(&thread);
    use_context_provider(|| talk);
    rsx! {}
}

fn ids(dom: &VirtualDom, talk: &Talk) -> Vec<i64> {
    dom.in_scope(ScopeId::APP, || {
        let rows = talk.rows.peek();
        rows.iter().flatten().map(|row| row.id).collect()
    })
}

/// The other order's third page came after its first one, without the second.
#[tokio::test]
async fn a_page_asked_for_before_the_discussion_was_turned_round_leaves_no_gap() {
    let slow = Slow::default();
    let answers = slow.clone();
    let server = serve(move |asked| answers.answer(asked));
    let mut dom = VirtualDom::new_with_props(Discussion, DiscussionProps { server });
    dom.rebuild_in_place();
    let talk = dom.in_scope(ScopeId::APP, consume_context::<Talk>);
    live(&mut dom, |dom| ids(dom, &talk).len() == 100).await;
    dom.in_scope(ScopeId::APP, || talk.load_more());
    live(&mut dom, |dom| ids(dom, &talk).len() == 200).await;
    slow.change(|kept| kept.held = Some("200 false".into()));
    dom.in_scope(ScopeId::APP, || {
        talk.turn();
        talk.load_more();
    });
    live(&mut dom, |dom| ids(dom, &talk).first() == Some(&1)).await;
    slow.change(|kept| kept.held = None);
    live(&mut dom, |dom| ids(dom, &talk).len() == 200).await;
    assert_eq!(ids(&dom, &talk), (1..=200).collect::<Vec<_>>());
    slow.change(|kept| assert_eq!(kept.asked.last().map(String::as_str), Some("100 false")));
}

/// The refresh showed only the pages that were open when it began.
#[tokio::test]
async fn a_page_opened_while_the_discussion_is_refreshed_stays() {
    let slow = Slow::default();
    let answers = slow.clone();
    let server = serve(move |asked| answers.answer(asked));
    let mut dom = VirtualDom::new_with_props(Discussion, DiscussionProps { server });
    dom.rebuild_in_place();
    let talk = dom.in_scope(ScopeId::APP, consume_context::<Talk>);
    live(&mut dom, |dom| ids(dom, &talk).len() == 100).await;
    dom.in_scope(ScopeId::APP, || talk.load_more());
    live(&mut dom, |dom| ids(dom, &talk).len() == 200).await;
    slow.change(|kept| {
        kept.held = Some("100 true".into());
        kept.asked.clear();
    });
    dom.in_scope(ScopeId::APP, || talk.refresh());
    let is_asked =
        |question: &str| slow.change(|kept| kept.asked.iter().any(|one| one == question));
    live(&mut dom, |_| is_asked("100 true")).await;
    dom.in_scope(ScopeId::APP, || talk.load_more());
    live(&mut dom, |dom| ids(dom, &talk).len() == 300).await;
    slow.change(|kept| {
        kept.held = None;
        kept.asked.clear();
    });
    live(&mut dom, |dom| {
        assert_eq!(ids(dom, &talk).len(), 300);
        is_asked("200 true")
    })
    .await;
    assert_eq!(ids(&dom, &talk), (51..=350).rev().collect::<Vec<_>>());
}

/// The first page was read before the like, and the last one came after it.
#[tokio::test]
async fn a_like_given_while_the_discussion_is_refreshed_stays() {
    let slow = Slow::default();
    let answers = slow.clone();
    let server = serve(move |asked| answers.answer(asked));
    let mut dom = VirtualDom::new_with_props(Discussion, DiscussionProps { server });
    dom.rebuild_in_place();
    let talk = dom.in_scope(ScopeId::APP, consume_context::<Talk>);
    live(&mut dom, |dom| ids(dom, &talk).len() == 100).await;
    dom.in_scope(ScopeId::APP, || talk.load_more());
    live(&mut dom, |dom| ids(dom, &talk).len() == 200).await;
    slow.change(|kept| {
        kept.held = Some("100 true".into());
        kept.asked.clear();
    });
    dom.in_scope(ScopeId::APP, || talk.refresh());
    let is_asked =
        |question: &str| slow.change(|kept| kept.asked.iter().any(|one| one == question));
    live(&mut dom, |_| is_asked("100 true")).await;
    slow.change(|kept| {
        kept.liked = Some(ALL);
        kept.held = None;
        kept.asked.clear();
    });
    let first = i64::try_from(ALL).expect("a small number");
    dom.in_scope(ScopeId::APP, || talk.mark(first, Some(Mark::Like)));
    live(&mut dom, |dom| {
        let is_liked = dom.in_scope(ScopeId::APP, || {
            talk.rows
                .peek()
                .iter()
                .flatten()
                .next()
                .map(|row| (row.liked_by_me, row.likes))
        });
        assert_eq!(is_liked, Some((true, 1)));
        is_asked("100 true")
    })
    .await;
}
