/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 12:03:42.698215
+ Revised: 	2026/12/28 13:23:33.749933
*/

//! A book that is found when nobody wants it any more.

use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering::SeqCst};
use std::thread;
use std::time::Duration;

use dioxus::prelude::*;
use renar_ui_shared::testing::{live, serve, use_app_on};

use super::{Isbn, Outcome, use_isbn};

const ISBN: &str = "9780306406157";
/// Long enough for an answer that is there to be heard.
const A_MOMENT: Duration = Duration::from_millis(200);

/// The books found, by ISBN.
#[derive(Clone, Copy)]
struct Found(Signal<Vec<String>>);

#[component]
fn Panel(server: String) -> Element {
    use_app_on(&server);
    let mut found = use_context_provider(|| Found(Signal::new(Vec::new())));
    let isbn = use_isbn(move |book| found.0.write().push(book.isbn));
    use_context_provider(|| isbn);
    rsx! {}
}

/// The address of a server that knows every book, and answers once `is_open`.
fn library(is_open: Arc<AtomicBool>) -> String {
    serve(move |_| {
        while !is_open.load(SeqCst) {
            thread::sleep(Duration::from_millis(1));
        }
        let book = r#"{"title": {"id": 1, "type": "book", "title": "Winter Meridian"}, "edition": {"edition_id": 7}}"#;
        (200, book.into())
    })
}

/// A page that looks a book up in `server`, and its lookup.
fn looking(server: String) -> (VirtualDom, Isbn) {
    let mut dom = VirtualDom::new_with_props(Panel, PanelProps { server });
    dom.rebuild_in_place();
    let isbn = dom.in_scope(ScopeId::APP, consume_context::<Isbn>);
    dom.in_scope(ScopeId::APP, || {
        isbn.toggle();
        isbn.typed.write(ISBN);
        isbn.look_up();
        assert_eq!(*isbn.outcome.peek(), Outcome::Looking);
    });
    (dom, isbn)
}

fn found(dom: &VirtualDom) -> Vec<String> {
    dom.in_scope(ScopeId::APP, || consume_context::<Found>().0.cloned())
}

/// A book opened by itself after the panel was closed, and took the place of an edition picked meanwhile.
#[tokio::test]
async fn a_book_found_after_the_reader_gave_it_up_is_dropped() {
    let is_open = Arc::new(AtomicBool::new(true));
    let (mut dom, _) = looking(library(is_open.clone()));
    live(&mut dom, |dom| !found(dom).is_empty()).await;
    assert_eq!(found(&dom), [ISBN]);
    for then in [Isbn::toggle, Isbn::close, Isbn::give_up] {
        is_open.store(false, SeqCst);
        let (mut dom, isbn) = looking(library(is_open.clone()));
        dom.in_scope(ScopeId::APP, || then(isbn));
        is_open.store(true, SeqCst);
        let late = live(&mut dom, |dom| !found(dom).is_empty());
        let late = tokio::time::timeout(A_MOMENT, late).await;
        assert!(late.is_err(), "the book is found all the same");
        let outcome = dom.in_scope(ScopeId::APP, || isbn.outcome.peek().clone());
        assert_eq!(outcome, Outcome::Quiet);
    }
}
