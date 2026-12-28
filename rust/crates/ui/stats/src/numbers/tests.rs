/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 13:50:20.331069
+ Revised: 	2026/12/28 16:33:09.008133
*/

//! In which order the answers about the reader's place may come.

use std::sync::atomic::{AtomicI32, Ordering};
use std::sync::{Arc, Condvar, Mutex};
use std::time::{Duration, Instant};

use dioxus::prelude::*;
use renar_platform_api::Api;
use renar_ui_shared::testing::{live, serve, use_app_on};

use super::{Numbers, Standing};

#[component]
fn Known(server: String) -> Element {
    use_app_on(&server);
    use_context_provider(Numbers::new);
    rsx! {}
}

/// The place in the ranking: each time it is asked for the reader stands one lower. The first answer waits for the test.
#[derive(Clone, Default)]
struct Places {
    asked: Arc<AtomicI32>,
    first: Arc<(Mutex<bool>, Condvar)>,
}

impl Places {
    fn answer(&self, question: &str) -> (u16, String) {
        if !question.starts_with("GET /stats/ranking") {
            return (200, String::new());
        }
        let rank = self.asked.fetch_add(1, Ordering::SeqCst) + 1;
        if rank == 1 {
            let open = self.first.0.lock().expect("whole");
            drop(self.first.1.wait_while(open, |open| !*open).expect("whole"));
        }
        let ranking = format!(
            r#"{{"metric": "", "label": "", "unit": "", "rank": {rank}, "total_users": 9, "value": 1, "metrics": []}}"#
        );
        (200, ranking)
    }
}

/// The reader stood where they had stood before.
#[tokio::test]
async fn an_older_place_in_the_ranking_that_comes_last_is_dropped() {
    let places = Places::default();
    let answers = places.clone();
    let server = serve(move |question| answers.answer(question));
    let mut dom = VirtualDom::new_with_props(Known, KnownProps { server });
    dom.rebuild_in_place();
    let (numbers, api) = dom.in_scope(ScopeId::APP, || {
        (consume_context::<Numbers>(), consume_context::<Api>())
    });
    dom.in_scope(ScopeId::APP, || numbers.rank());
    live(&mut dom, |_| places.asked.load(Ordering::SeqCst) == 1).await;
    // what is written in between makes the second question another one
    api.read_all_notifications().await.expect("read");
    dom.in_scope(ScopeId::APP, || numbers.rank());
    let rank = |dom: &VirtualDom| {
        dom.in_scope(ScopeId::APP, || match &*numbers.standing.peek() {
            Some(Standing::At(ranking)) => ranking.rank,
            _ => 0,
        })
    };
    // on a slow computer a question is asked again, and the place is then lower still
    live(&mut dom, |dom| rank(dom) > 1).await;
    let newest = rank(&dom);
    *places.first.0.lock().expect("whole") = true;
    places.first.1.notify_all();
    let end = Instant::now() + Duration::from_millis(400);
    live(&mut dom, |_| Instant::now() >= end).await;
    assert_eq!(rank(&dom), newest);
}
