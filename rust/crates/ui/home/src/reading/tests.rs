/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 05:51:10.428759
+ Revised: 	2026/12/28 09:28:27.108084
*/

//! What a book's card keeps back when it goes, or when the app is about to close. No request reaches the server here, so
//! the complaint about one says that it was sent.

use dioxus::prelude::*;
use renar_model_api::Entry;
use renar_platform_api::Api;
use renar_ui_shared::testing::{settle, use_app};
use renar_ui_shared::{Toasts, unsent};

use super::{Reading, use_reading};

fn book() -> Entry {
    serde_json::from_value(serde_json::json!({
        "id": 1, "media_type": "book", "title": "Winter Meridian", "display_title": "Winter Meridian",
        "status": "watching", "episodes_watched": 0, "is_favorite": false, "pages_read": 42, "pages_total": 300,
        "created_at": "2026-12-24T20:00:00Z", "updated_at": "2026-12-24T20:00:00Z"
    }))
    .expect("a library entry")
}

#[component]
fn Card() -> Element {
    let reading = use_reading(&book());
    use_context::<Signal<Option<Reading>>>().set(Some(reading));
    rsx! {}
}

fn app() -> Element {
    use_app();
    use_context_provider(|| Signal::new(None::<Reading>));
    let shown = use_context_provider(|| Signal::new(true));
    rsx! {
        if shown() {
            Card {}
        }
    }
}

/// The app after the reader did `act` on the card and `then` happened.
fn after(act: fn(&Reading), then: fn()) -> VirtualDom {
    let mut dom = VirtualDom::new(app);
    dom.rebuild_in_place();
    dom.in_scope(ScopeId::APP, || {
        let card = *consume_context::<Signal<Option<Reading>>>().peek();
        act(card.as_ref().expect("a card"));
    });
    settle(&mut dom);
    dom.in_scope(ScopeId::APP, then);
    settle(&mut dom);
    dom
}

fn is_sent(dom: &VirtualDom) -> bool {
    dom.in_scope(ScopeId::APP, || consume_context::<Toasts>().now().is_some())
}

fn go() {
    consume_context::<Signal<bool>>().set(false);
}

fn nothing() {}

fn close() {
    unsent().send();
}

fn tap(card: &Reading) {
    card.tap(10);
}

#[tokio::test]
async fn a_tap_that_still_waits_is_sent_when_the_card_goes_or_the_app_closes() {
    assert!(!is_sent(&after(tap, nothing)), "the next tap may come");
    assert!(is_sent(&after(tap, go)));
    assert!(is_sent(&after(tap, close)));
}

#[tokio::test]
async fn a_card_with_nothing_new_sends_nothing() {
    assert!(!is_sent(&after(|_| {}, go)));
    assert!(!is_sent(&after(|_| {}, close)));
    assert!(!is_sent(&after(|card| card.typing("no page".into()), go)));
}

#[tokio::test]
async fn a_page_still_in_its_field_is_sent_when_the_card_goes() {
    assert!(is_sent(&after(|card| card.typing("50".into()), go)));
}

#[tokio::test]
async fn nothing_is_sent_for_a_reader_who_signed_out() {
    let signed_out = || {
        consume_context::<Api>().sign_out();
        go();
    };
    assert!(!is_sent(&after(tap, signed_out)));
}

/// The page on the card, and the text of its field.
fn shown(dom: &VirtualDom) -> (i32, String) {
    dom.in_scope(ScopeId::APP, || {
        let card = *consume_context::<Signal<Option<Reading>>>().peek();
        let card = card.expect("a card");
        (card.pages().shown(), card.text())
    })
}

/// The tap moved on from the page before, and the typed one was lost.
#[tokio::test]
async fn a_tap_right_after_typing_a_page_moves_on_from_that_page() {
    let at_once = after(
        |card| {
            card.typing("100".into());
            card.submit(); // the press takes the cursor out of the field
            card.tap(10);
        },
        nothing,
    );
    assert_eq!(shown(&at_once), (110, "110".into()));
    let typed = |card: &Reading| {
        card.typing("295".into());
        card.submit();
    };
    let dom = after(typed, || {
        let card = *consume_context::<Signal<Option<Reading>>>().peek();
        tap(card.as_ref().expect("a card"));
    });
    assert_eq!(shown(&dom), (300, "300".into()), "the last page");
}

#[tokio::test]
async fn a_tap_over_something_that_is_no_page_moves_on_from_the_shown_one() {
    let dom = after(
        |card| {
            card.typing("abc".into());
            card.submit();
            card.tap(10);
        },
        nothing,
    );
    assert_eq!(shown(&dom), (52, "52".into()));
}
