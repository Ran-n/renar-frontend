/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 10:35:48.599554
+ Revised: 	2026/12/28 10:41:46.063241
*/

//! Reviews whose answer crosses with what the reader does.

use std::sync::Arc;
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering::SeqCst};
use std::thread;
use std::time::Duration;

use dioxus::prelude::*;
use renar_model_api::Kind;
use renar_platform_api::{Mark, TitleRef};
use renar_ui_shared::testing::{live, serve, use_app_on};

use super::{Shelf, use_shelf};

#[component]
fn Reviewed(server: String) -> Element {
    use_app_on(&server);
    let title = TitleRef {
        kind: Kind::Film,
        id: Some(1),
        name: "Winter Meridian".into(),
    };
    let shelf = use_shelf(&title);
    use_context_provider(|| shelf);
    rsx! {}
}

fn review(likes: usize) -> String {
    let is_liked = likes > 0;
    format!(
        r#"[{{"id": 7, "title_id": 1, "user_id": 2, "username": "ana", "text": "Quiet", "rating": 80, "mine": false,
        "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z", "likes": {likes},
        "liked_by_me": {is_liked}}}]"#
    )
}

/// What the server has, and whether it keeps its answers back.
#[derive(Default)]
struct Server {
    asked: AtomicUsize,
    likes: AtomicUsize,
    is_shut: AtomicBool,
}

/// The server had read the reviews before the like, and its answer came after it.
#[tokio::test]
async fn a_like_given_while_the_reviews_load_again_stays() {
    let state = Arc::new(Server::default());
    let there = state.clone();
    let server = serve(move |_| {
        let read = review(there.likes.load(SeqCst));
        there.asked.fetch_add(1, SeqCst);
        while there.is_shut.load(SeqCst) {
            thread::sleep(Duration::from_millis(1));
        }
        (200, read)
    });
    let mut dom = VirtualDom::new_with_props(Reviewed, ReviewedProps { server });
    dom.rebuild_in_place();
    let shelf = dom.in_scope(ScopeId::APP, consume_context::<Shelf>);
    let shown = |dom: &VirtualDom| {
        dom.in_scope(ScopeId::APP, || {
            let rows = shelf.rows.peek();
            rows.iter().flatten().next().map(|row| row.likes)
        })
    };
    live(&mut dom, |dom| shown(dom) == Some(0)).await;
    state.is_shut.store(true, SeqCst);
    dom.in_scope(ScopeId::APP, || shelf.reload());
    live(&mut dom, |_| state.asked.load(SeqCst) == 2).await;
    state.likes.store(1, SeqCst);
    dom.in_scope(ScopeId::APP, || shelf.mark(7, Some(Mark::Like)));
    state.is_shut.store(false, SeqCst);
    live(&mut dom, |dom| {
        assert_eq!(shown(dom), Some(1));
        state.asked.load(SeqCst) == 3
    })
    .await;
}
