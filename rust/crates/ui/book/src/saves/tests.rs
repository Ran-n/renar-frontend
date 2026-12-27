/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 20:41:46.930750
+ Revised: 	2026/12/27 20:41:46.930750
*/

//! What goes to the server when the page is left with something typed in a field.

use dioxus::prelude::*;
use renar_model_api::{Entry, EntryChange};
use renar_platform_api::ApiError;
use renar_ui_shared::Opening;
use renar_ui_shared::testing::{settle, use_app};
use serde_json::json;

use super::{After, use_leaving, use_saves};
use crate::store::use_book;
use crate::testing::entry;
use crate::typed::use_typed;

/// What the reader does in the field before leaving.
#[derive(Clone, Copy, PartialEq)]
enum Does {
    Type(&'static str),
    /// Takes the cursor out of it.
    Blur,
}

/// The texts put in a request, in order.
#[derive(Clone, Copy)]
struct Written(Signal<Vec<String>>);

impl Written {
    fn note(mut self, text: String) -> EntryChange {
        self.0.write().push(text);
        EntryChange::default()
    }
}

/// A field wired as the notes are, in which `does` happens as soon as it is drawn.
#[component]
fn Page(does: Vec<Does>, open: Signal<bool>) -> Element {
    let own = entry(&json!({"notes": "old"}));
    let book = use_book(&Opening::from(own));
    let typed = use_typed("old");
    let stored = |entry: &Entry| entry.notes.clone().unwrap_or_default();
    let saves = use_saves(book, String::new(), stored);
    let written = use_context::<Written>();
    let write = move |text| written.note(text);
    use_leaving(&saves, move || typed.left(), write);
    use_hook(|| {
        for what in does {
            match what {
                Does::Type(text) => typed.edited(text.to_owned()),
                Does::Blur => {
                    let after = After {
                        saved: || {},
                        failed: |_: &ApiError| {},
                    };
                    saves.choose(typed.hand_over(), write, after);
                }
            }
        }
        let mut open = open;
        open.set(false);
    });
    rsx! {}
}

fn written_after(does: &[Does]) -> Vec<String> {
    fn app(does: Vec<Does>) -> Element {
        use_app();
        use_context_provider(|| Written(Signal::new(Vec::new())));
        let open = use_signal(|| true);
        rsx! {
            if open() {
                Page { does, open }
            }
        }
    }
    let mut dom = VirtualDom::new_with_props(app, does.to_vec());
    dom.rebuild_in_place();
    settle(&mut dom);
    dom.in_scope(ScopeId::APP, || {
        let Written(written) = consume_context();
        written.peek().clone()
    })
}

#[test]
fn what_was_typed_is_saved_on_leaving_and_only_once() {
    use Does::{Blur, Type};
    assert_eq!(written_after(&[]), [""; 0]);
    assert_eq!(written_after(&[Type("new")]), ["new"]);
    assert_eq!(written_after(&[Type("new"), Blur]), ["new"]);
    assert_eq!(written_after(&[Type("new"), Type("old")]), [""; 0]);
}

#[test]
fn what_waits_for_an_earlier_save_goes_out_after_it() {
    use Does::{Blur, Type};
    let typed = [Type("one"), Blur, Type("two")];
    assert_eq!(written_after(&typed), ["one", "two"]);
    let queued = [Type("one"), Blur, Type("two"), Blur];
    assert_eq!(written_after(&queued), ["one", "two"]);
}
