/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 12:19:21.953559
+ Revised: 	2026/12/28 13:17:08.746745
*/

//! When the shelf is loaded, and in which order its answers may come.

use std::sync::{Arc, Condvar, Mutex};
use std::time::Duration;

use dioxus::prelude::*;
use renar_model_api::Status;
use renar_platform_api::{Api, LibraryFilter};
use renar_platform_settings::Settings;
use renar_ui_shared::testing::{live, serve, settle, use_app, use_app_on};
use renar_ui_shared::{Change, Nav, Screen};

use super::{Library, Tail};
use crate::rows::samples::entry;

/// How often the shelf was asked for.
fn loads(dom: &VirtualDom) -> u64 {
    dom.in_scope(ScopeId::APP, || consume_context::<Library>().load.cloned())
}

/// The next page was dropped for the load, and the reader at the end had to scroll away and back.
#[test]
fn a_page_on_its_way_follows_the_load_that_takes_its_place() {
    fn app() -> Element {
        use_app();
        use_context_provider(Settings::default);
        use_context_provider(Library::new);
        rsx! {}
    }
    let mut dom = VirtualDom::new(app);
    dom.rebuild_in_place();
    dom.in_scope(ScopeId::APP, || {
        let mut library = consume_context::<Library>();
        library.rows.set(Some(Vec::new()));
        library.tail.set(Tail::More);
        library.load();
        assert!(!library.at_the_end.cloned());
        library.loading.set(false);
        library.load_more();
        library.load();
        assert!(library.at_the_end.cloned());
        library.start();
        assert!(
            !library.at_the_end.cloned(),
            "another shelf begins at its top"
        );
    });
}

#[test]
fn a_change_elsewhere_loads_the_shelf_once_when_the_reader_returns() {
    fn app() -> Element {
        use_app();
        use_context_provider(Settings::default);
        use_context_provider(Library::new);
        rsx! {}
    }
    let mut dom = VirtualDom::new(app);
    dom.rebuild_in_place();
    dom.in_scope(ScopeId::APP, || {
        consume_context::<Nav>().go(Screen::Stats);
        let library = consume_context::<Library>();
        library.heard(Change::Everything);
        library.heard(Change::Everything);
    });
    settle(&mut dom);
    assert_eq!(loads(&dom), 0, "nobody sees it");
    for _ in 0..2 {
        dom.in_scope(ScopeId::APP, || {
            consume_context::<Nav>().go(Screen::Library);
            consume_context::<Library>().returned();
        });
        settle(&mut dom);
    }
    assert_eq!(loads(&dom), 1, "and only if something changed");
    dom.in_scope(ScopeId::APP, || {
        consume_context::<Library>().heard(Change::Everything);
    });
    assert_eq!(loads(&dom), 2, "an open one at once");
}

/// What the server has, and the question whose answer waits for the test.
struct Kept {
    titles: Vec<i64>,
    unread: i32,
    asked: Vec<String>,
    held: Option<&'static str>,
}

#[derive(Clone)]
struct Slow(Arc<(Mutex<Kept>, Condvar)>);

impl Slow {
    fn new() -> Self {
        let kept = Kept {
            titles: (1..=500).rev().collect(),
            unread: 5,
            asked: Vec::new(),
            held: None,
        };
        Self(Arc::new((Mutex::new(kept), Condvar::new())))
    }

    fn change<T>(&self, change: impl FnOnce(&mut Kept) -> T) -> T {
        let changed = change(&mut self.0.0.lock().expect("whole"));
        self.0.1.notify_all();
        changed
    }

    fn was_asked(&self, question: &str) -> bool {
        self.change(|kept| kept.asked.iter().any(|asked| asked.contains(question)))
    }

    fn answer(&self, asked: &str) -> (u16, String) {
        let unread = self.change(|kept| {
            kept.asked.push(asked.to_owned());
            kept.unread
        });
        let kept = self.0.0.lock().expect("whole");
        // a count made after the held one doesn't wait
        let is_held = |kept: &mut Kept| {
            let is_named = kept.held.is_some_and(|held| asked.contains(held));
            is_named && (unread == 5 || !asked.contains("unread_count"))
        };
        let kept = self.0.1.wait_while(kept, is_held).expect("whole");
        let body = if asked.contains("unread_count") {
            format!(r#"{{"count": {unread}}}"#)
        } else if asked.starts_with("GET /media?") {
            let part = |name: &str| {
                let (_, rest) = asked.split_once(name)?;
                rest.split('&').next()?.parse::<usize>().ok()
            };
            let from = part("offset=").unwrap_or(0);
            let page = kept.titles.iter().skip(from);
            let page: Vec<_> = page
                .take(part("limit=").expect("a size"))
                .map(|id| entry(*id))
                .collect();
            serde_json::to_string(&page).expect("plain data")
        } else {
            String::new()
        };
        (200, body)
    }
}

#[component]
fn Shelf(server: String) -> Element {
    use_app_on(&server);
    use_context_provider(Settings::default);
    use_context_provider(Library::new);
    rsx! {}
}

fn shelf(slow: &Slow) -> (VirtualDom, Library) {
    let answers = slow.clone();
    let server = serve(move |asked| answers.answer(asked));
    let mut dom = VirtualDom::new_with_props(Shelf, ShelfProps { server });
    dom.rebuild_in_place();
    let library = dom.in_scope(ScopeId::APP, consume_context::<Library>);
    (dom, library)
}

fn ids(dom: &VirtualDom, library: &Library) -> Vec<i64> {
    dom.in_scope(ScopeId::APP, || {
        let rows = library.rows.peek();
        rows.iter().flatten().map(|row| row.id).collect()
    })
}

/// The next page began a place after the hole, and one title was nowhere until the shelf was loaded again.
#[tokio::test]
async fn a_title_that_leaves_while_the_next_page_comes_hides_no_other() {
    let gone = |id| Change::Removed(id);
    let finished = |id| {
        let mut entry = entry(id);
        entry.status = Status::Completed;
        Change::Entry(Box::new(entry))
    };
    for change in [gone as fn(i64) -> Change, finished] {
        let slow = Slow::new();
        let (mut dom, mut library) = shelf(&slow);
        dom.in_scope(ScopeId::APP, || {
            library.filter.set(LibraryFilter {
                status: Some(Status::Watching),
                ..LibraryFilter::default()
            });
            library.load();
        });
        live(&mut dom, |dom| !ids(dom, &library).is_empty()).await;
        let size = ids(&dom, &library).len();
        let next: &'static str = format!("offset={size}").leak();
        slow.change(|kept| kept.held = Some(next));
        dom.in_scope(ScopeId::APP, || library.load_more());
        live(&mut dom, |_| slow.was_asked(next)).await;
        slow.change(|kept| kept.titles.retain(|id| *id != 498));
        dom.in_scope(ScopeId::APP, || library.heard(change(498)));
        slow.change(|kept| kept.held = None);
        live(&mut dom, |dom| ids(dom, &library).len() > size).await;
        let shown = ids(&dom, &library);
        slow.change(|kept| assert_eq!(shown[..], kept.titles[..shown.len()]));
    }
}

/// The bell rang for notifications that had been read.
#[tokio::test]
async fn an_older_count_of_the_unread_that_comes_last_is_dropped() {
    let slow = Slow::new();
    let (mut dom, library) = shelf(&slow);
    slow.change(|kept| kept.held = Some("unread_count"));
    dom.in_scope(ScopeId::APP, || library.count_unread());
    live(&mut dom, |_| slow.was_asked("unread_count")).await;
    // what was read in between makes the second question another one
    let api = dom.in_scope(ScopeId::APP, consume_context::<Api>);
    api.read_all_notifications().await.expect("read");
    slow.change(|kept| kept.unread = 2);
    dom.in_scope(ScopeId::APP, || library.count_unread());
    let unread = |dom: &VirtualDom| dom.in_scope(ScopeId::APP, || *library.unread.peek());
    live(&mut dom, |dom| unread(dom) == 2).await;
    slow.change(|kept| kept.held = None);
    let end = std::time::Instant::now() + Duration::from_millis(400);
    live(&mut dom, |_| std::time::Instant::now() >= end).await;
    assert_eq!(unread(&dom), 2);
}
