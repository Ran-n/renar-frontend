/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 19:28:36.514516
+ Revised: 	2026/12/28 07:30:14.950445
*/

//! A button that couldn't be pressed when it was drawn, and can be later.

use std::cell::Cell;
use std::rc::Rc;

use dioxus::core::{ElementId, Mutation, Mutations};
use dioxus::prelude::*;
use dioxus_html::{
    PlatformEventData, SerializedHtmlEventConverter, SerializedMouseData, set_event_converter,
};

use renar_model_i18n::Lang;

use super::{Icon, IconButton, Symbol};
use crate::Words;
use crate::testing::told;

thread_local! {
    static CAN_SAVE: Cell<bool> = const { Cell::new(false) };
    static SAVED: Cell<u32> = const { Cell::new(0) };
}

#[component]
fn Form() -> Element {
    let lang = use_signal(|| Lang::English);
    use_context_provider(|| Words::new(lang));
    rsx! {
        IconButton {
            symbol: Symbol::Tick, label: "Save", disabled: !CAN_SAVE.get(),
            onclick: move |_| SAVED.set(SAVED.get() + 1),
        }
    }
}

#[component]
fn Switch() -> Element {
    let lang = use_signal(|| Lang::English);
    use_context_provider(|| Words::new(lang));
    rsx! {
        IconButton {
            symbol: Symbol::Heart, label: "Favorite", of: "Quiet ones", pressed: false, onclick: move |_| {},
        }
        Icon { symbol: Symbol::Heart, name: "Favorite" }
        Icon { symbol: Symbol::Heart }
    }
}

#[test]
fn a_button_says_what_it_acts_on_and_whether_it_is_pressed() {
    let mut dom = VirtualDom::new(Switch);
    let drawn = dom.rebuild_to_vec();
    assert_eq!(
        told(&drawn, "aria-label"),
        ["Favorite: Quiet ones", "Favorite"]
    );
    assert_eq!(told(&drawn, "aria-pressed"), ["false"]);
    let hidden = told(&drawn, "aria-hidden");
    assert_eq!(
        hidden,
        ["true", "true"],
        "a drawing with a name isn't hidden"
    );
}

fn button_of(drawn: &Mutations) -> ElementId {
    let listener = drawn.edits.iter().find_map(|edit| match edit {
        Mutation::NewEventListener { id, .. } => Some(*id),
        _ => None,
    });
    listener.expect("the button listens")
}

fn redraw(dom: &mut VirtualDom) {
    dom.mark_dirty(ScopeId::APP);
    dom.render_immediate_to_vec();
}

/// One that got its handler only then ended the app, pressed after it was drawn once more.
#[test]
fn a_button_that_became_available_can_be_pressed() {
    set_event_converter(Box::new(SerializedHtmlEventConverter));
    let mut dom = VirtualDom::new(Form);
    let button = button_of(&dom.rebuild_to_vec());
    for pressed in 1..=2 {
        CAN_SAVE.set(true);
        redraw(&mut dom);
        redraw(&mut dom);
        let press = PlatformEventData::new(Box::new(SerializedMouseData::default()));
        let press = Event::new(Rc::new(press) as Rc<dyn std::any::Any>, true);
        dom.runtime().handle_event("click", press, button);
        assert_eq!(SAVED.get(), pressed);
        CAN_SAVE.set(false);
        redraw(&mut dom);
    }
}
