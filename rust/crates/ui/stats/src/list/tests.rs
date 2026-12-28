/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 09:27:31.567795
+ Revised: 	2026/12/28 09:27:31.567795
*/

//! What a list by the page asks for, and in which order its answers may come.

use std::cell::RefCell;

use dioxus::prelude::*;
use renar_platform_api::{ApiError, Page};
use renar_ui_shared::testing::{settle, use_app};
use tokio::sync::oneshot;

use super::{List, Source, joined};

thread_local! {
    /// Where the pages asked for start.
    static ASKED: RefCell<Vec<usize>> = const { RefCell::new(Vec::new()) };
    /// The newest row.
    static NEWEST: RefCell<i64> = const { RefCell::new(1000) };
}

/// A thousand rows, the newest first.
#[derive(Clone, Copy, PartialEq)]
struct Long;

impl Source for Long {
    type Row = i64;
    const SIZE: usize = 10;

    async fn page(self, from: usize) -> Result<Page<i64>, ApiError> {
        ASKED.with_borrow_mut(|asked| asked.push(from));
        let first = NEWEST.with_borrow(|newest| *newest) - i64::try_from(from).expect("small");
        Ok(Page {
            rows: (0..10).map(|row| first - row).collect(),
            more: true,
        })
    }

    fn id(row: &i64) -> Option<i64> {
        Some(*row)
    }
}

/// The pages asked for since the last time.
fn asked(dom: &mut VirtualDom) -> Vec<usize> {
    settle(dom);
    ASKED.take()
}

#[test]
fn a_list_loads_again_only_what_changed_and_only_as_far_as_the_reader_is() {
    fn app() -> Element {
        use_app();
        use_context_provider(|| List::new(Long));
        rsx! {}
    }
    let mut dom = VirtualDom::new(app);
    dom.rebuild_in_place();
    let run = |dom: &VirtualDom, act: fn(List<Long>)| {
        dom.in_scope(ScopeId::APP, || act(consume_context()));
    };
    run(&dom, List::check);
    assert_eq!(asked(&mut dom), [0], "nothing was there");
    for _ in 0..4 {
        run(&dom, List::load_more);
        settle(&mut dom);
    }
    assert_eq!(ASKED.take(), [10, 20, 30, 40]);
    run(&dom, List::check);
    assert_eq!(asked(&mut dom), [0], "the first page is as it was");
    run(&dom, |mut list| list.now.write().sight = 12);
    run(&dom, List::refresh);
    assert_eq!(asked(&mut dom), [0, 10, 20], "a page past the reader");
    NEWEST.set(1001);
    run(&dom, List::check);
    assert_eq!(asked(&mut dom), [0, 0, 10, 20], "a new row came");
}

#[test]
fn a_load_that_was_overtaken_asks_for_nothing_more() {
    fn app() -> Element {
        use_app();
        use_context_provider(|| List::new(Long));
        rsx! {}
    }
    let mut dom = VirtualDom::new(app);
    dom.rebuild_in_place();
    dom.in_scope(ScopeId::APP, || {
        let list = consume_context::<List<Long>>();
        list.refresh();
        list.refresh();
        list.refresh();
    });
    assert_eq!(asked(&mut dom), [0]);
}

#[derive(Clone, Copy, PartialEq)]
struct Named;
#[derive(Clone, Copy, PartialEq)]
struct Unnamed;

impl Source for Named {
    type Row = i64;
    const SIZE: usize = 3;

    async fn page(self, _: usize) -> Result<Page<i64>, ApiError> {
        Err(ApiError::Unreachable)
    }

    fn id(row: &i64) -> Option<i64> {
        Some(*row)
    }
}

impl Source for Unnamed {
    type Row = i64;
    const SIZE: usize = 3;

    async fn page(self, _: usize) -> Result<Page<i64>, ApiError> {
        Err(ApiError::Unreachable)
    }

    fn id(_: &i64) -> Option<i64> {
        None
    }
}

fn pages() -> Vec<Page<i64>> {
    let page = |rows, more| Page { rows, more };
    vec![page(vec![5, 4, 3], true), page(vec![3, 2], false)]
}

#[test]
fn a_row_that_moved_between_two_pages_is_shown_once_and_still_counted() {
    let all = joined::<Named>(pages());
    assert_eq!(
        (all.rows, all.asked, all.more),
        (vec![5, 4, 3, 2], 5, false)
    );
}

#[test]
fn rows_nobody_can_tell_apart_are_all_shown() {
    assert_eq!(joined::<Unnamed>(pages()).rows, [5, 4, 3, 3, 2]);
}

/// A page that was asked for and not answered: where it starts, and what it will say.
type Asked = (usize, oneshot::Sender<Page<i64>>, Page<i64>);

thread_local! {
    static WAITING: RefCell<Vec<Asked>> = const { RefCell::new(Vec::new()) };
}

/// As [`Long`], but each page waits until the test lets it come.
#[derive(Clone, Copy, PartialEq)]
struct Slow;

impl Source for Slow {
    type Row = i64;
    const SIZE: usize = 10;

    async fn page(self, from: usize) -> Result<Page<i64>, ApiError> {
        let (answer, answered) = oneshot::channel();
        let page = Long.page(from).await?;
        WAITING.with_borrow_mut(|waiting| waiting.push((from, answer, page)));
        answered.await.map_err(|_| ApiError::Unreachable)
    }

    fn id(row: &i64) -> Option<i64> {
        Some(*row)
    }
}

/// Where the pages on their way start.
fn waiting(dom: &mut VirtualDom) -> Vec<usize> {
    settle(dom);
    WAITING.with_borrow_mut(|waiting| {
        waiting.retain(|(_, answer, _)| !answer.is_closed());
        waiting.iter().map(|(from, ..)| *from).collect()
    })
}

/// Lets every page come, the one asked for first before the others, and those asked for because of it.
fn let_come(dom: &mut VirtualDom) {
    while !waiting(dom).is_empty() {
        let (_, answer, page) = WAITING.with_borrow_mut(|waiting| waiting.remove(0));
        answer.send(page).expect("somebody waits");
    }
}

fn act(dom: &VirtualDom, act: impl FnOnce(List<Slow>)) {
    dom.in_scope(ScopeId::APP, || act(consume_context()));
}

fn rows(dom: &VirtualDom) -> Vec<i64> {
    let rows = dom.in_scope(ScopeId::APP, || {
        consume_context::<List<Slow>>().rows.peek().clone()
    });
    rows.expect("rows")
}

/// The rows from `newest` down, `count` of them.
fn down(newest: i64, count: i64) -> Vec<i64> {
    (0..count).map(|row| newest - row).collect()
}

/// Three pages of a slow list, whose reader is still at its top.
fn three_pages() -> VirtualDom {
    fn app() -> Element {
        use_app();
        use_context_provider(|| List::new(Slow));
        rsx! {}
    }
    let mut dom = VirtualDom::new(app);
    dom.rebuild_in_place();
    act(&dom, List::refresh);
    let_come(&mut dom);
    for _ in 0..2 {
        act(&dom, List::load_more);
        let_come(&mut dom);
    }
    assert_eq!(rows(&dom), down(1000, 30));
    dom
}

/// The page after the thirtieth row came after the tenth, and what was between was never shown.
#[test]
fn a_page_asked_for_during_a_refresh_follows_the_rows_the_refresh_brings() {
    let mut dom = three_pages();
    act(&dom, List::refresh);
    settle(&mut dom);
    act(&dom, List::load_more);
    let_come(&mut dom);
    assert_eq!(rows(&dom), down(1000, 20), "one page and the next");
}

/// The reader at the end had to scroll up and down again.
#[test]
fn a_page_on_its_way_is_asked_for_again_after_a_refresh() {
    let mut dom = three_pages();
    act(&dom, List::load_more);
    settle(&mut dom);
    act(&dom, |list| {
        list.refresh();
        assert!(*list.fetching.peek(), "the foot of the list still says so");
    });
    let_come(&mut dom);
    assert_eq!(rows(&dom), down(1000, 20));
    act(&dom, |list| assert!(!*list.fetching.peek()));
}

/// Marking a notification as read hid the one that had just come.
#[test]
fn a_change_of_the_rows_does_not_lose_a_refresh() {
    let mut dom = three_pages();
    NEWEST.set(1001);
    act(&dom, List::refresh);
    settle(&mut dom);
    act(&dom, |list| list.remove(995));
    let_come(&mut dom);
    assert_eq!(rows(&dom)[0], 1001);
    act(&dom, List::refresh);
    settle(&mut dom);
    act(&dom, List::clear);
    let_come(&mut dom);
    assert_eq!(
        rows(&dom),
        down(1001, 10),
        "what came after they were deleted"
    );
    act(&dom, |list| list.remove(1000));
    assert_eq!(waiting(&mut dom), [0; 0], "nothing was on its way");
}

#[test]
fn a_change_of_the_rows_does_not_lose_the_next_page() {
    let mut dom = three_pages();
    act(&dom, List::load_more);
    settle(&mut dom);
    act(&dom, |list| list.remove(995));
    assert_eq!(waiting(&mut dom), [29]);
}

/// A row that takes itself out, as somebody unblocked does: the refresh must not go with it.
#[component]
fn Going(onpressed: EventHandler) -> Element {
    use_hook(|| {
        consume_context::<List<Slow>>().remove(1000);
        onpressed.call(());
    });
    rsx! {}
}

#[test]
fn a_refresh_outlives_the_row_that_was_taken_out() {
    fn app() -> Element {
        use_app();
        use_context_provider(|| List::new(Slow));
        let mut shows_row = use_context_provider(|| Signal::new(false));
        rsx! {
            if shows_row() {
                Going { onpressed: move |()| shows_row.set(false) }
            }
        }
    }
    let mut dom = VirtualDom::new(app);
    dom.rebuild_in_place();
    act(&dom, List::refresh);
    settle(&mut dom);
    dom.in_scope(ScopeId::APP, || consume_context::<Signal<bool>>().set(true));
    let_come(&mut dom);
    assert_eq!(rows(&dom), down(1000, 10));
}
