/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 23:46:58.091810
+ Revised: 	2026/12/27 23:46:58.091810
*/

//! Which open dialog Back and Escape are for.

use dioxus::prelude::*;

use super::{Dialog, Dialogs};
use crate::testing::{settle, use_app};
use crate::{Nav, Screen, Within};

/// The titles of the dialogs that were closed.
type Closed = Signal<Vec<&'static str>>;

#[component]
fn Asks(title: &'static str) -> Element {
    let mut closed = use_context::<Closed>();
    let mut open = use_signal(|| true);
    rsx! {
        if open() {
            Dialog { title, actions: rsx! {},
                onclose: move |()| {
                    open.set(false);
                    closed.write().push(title);
                },
            }
        }
    }
}

/// The lists have a dialog.
#[component]
fn OnScreen(number: u64, screen: Screen) -> Element {
    use_context_provider(|| Within(number));
    rsx! {
        if screen == Screen::Lists {
            Asks { title: "lists" }
        }
    }
}

fn app() -> Element {
    use_app();
    use_context_provider(|| Signal::new(Vec::<&'static str>::new()));
    let over = use_context_provider(|| Signal::new(false));
    let nav = use_context::<Nav>();
    rsx! {
        for layer in nav.layers() {
            OnScreen { key: "{layer.key}", number: layer.key, screen: layer.screen }
        }
        if over() {
            Asks { title: "over all" }
        }
    }
}

/// Presses Back as the workspace does; whether a dialog took it.
fn press_back(dom: &mut VirtualDom) -> bool {
    let taken = dom.in_scope(ScopeId::APP, || {
        consume_context::<Dialogs>().close_newest(consume_context::<Nav>())
    });
    settle(dom);
    taken
}

fn go(dom: &mut VirtualDom, to: impl FnOnce(Nav)) {
    dom.in_scope(ScopeId::APP, || to(consume_context::<Nav>()));
    settle(dom);
}

fn closed(dom: &VirtualDom) -> Vec<&'static str> {
    dom.in_scope(ScopeId::APP, || consume_context::<Closed>().peek().clone())
}

#[test]
fn a_dialog_on_a_covered_screen_waits_for_it() {
    let mut dom = VirtualDom::new(app);
    dom.rebuild_in_place();
    go(&mut dom, |nav| nav.go(Screen::Lists));
    go(&mut dom, |nav| nav.go(Screen::BadgeCard));
    assert!(!press_back(&mut dom), "back is the open screen's");
    go(&mut dom, Nav::back);
    assert!(press_back(&mut dom));
    assert_eq!(closed(&dom), ["lists"]);
    assert!(!press_back(&mut dom));
}

#[test]
fn a_dialog_over_every_screen_is_always_closed_by_back() {
    let mut dom = VirtualDom::new(app);
    dom.rebuild_in_place();
    go(&mut dom, |_| consume_context::<Signal<bool>>().set(true));
    go(&mut dom, |nav| nav.go(Screen::BadgeCard));
    assert!(press_back(&mut dom));
    assert_eq!(closed(&dom), ["over all"]);
}
