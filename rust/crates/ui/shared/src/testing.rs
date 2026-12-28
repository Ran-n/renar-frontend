/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 20:41:41.080768
+ Revised: 	2026/12/28 07:30:15.221693
*/

//! What the tests of the screens' crates drive a part of the app with: everything it finds in the context, no window,
//! and a server that no request reaches. Only built for tests (the feature `testing`).

use std::pin::pin;
use std::task::{Context, Waker};

use dioxus::core::{AttributeValue, Mutation, Mutations};
use dioxus::prelude::*;
use renar_model_i18n::Lang;
use renar_platform_api::Api;

use crate::{Account, Changes, Dialogs, Nav, Screen, Toasts, Trail, Words};

/// More rounds than any test needs: one that never settles fails instead of hanging.
const ROUNDS: u32 = 1000;

/// Provides what the app gives its screens, in English, with the Library open. Every request fails at once, before it
/// leaves the device, and never as an ended session: that would touch what is saved.
pub fn use_app() {
    use_context_provider(|| Api::at("nowhere", Some("token")));
    let lang = use_signal(|| Lang::English);
    use_context_provider(|| Words::new(lang));
    use_context_provider(Account::new);
    use_context_provider(Changes::new);
    use_context_provider(Dialogs::new);
    use_context_provider(Toasts::new);
    let trail = use_signal(|| Trail::new(Screen::Library));
    use_context_provider(|| Nav::new(trail));
}

/// The values the attribute `name` got in `drawn`, in the order it is drawn. Not those that are written out in the markup
/// itself, which never change.
#[must_use]
pub fn told(drawn: &Mutations, name: &str) -> Vec<String> {
    let attributes = drawn.edits.iter().filter_map(|edit| match edit {
        Mutation::SetAttribute {
            name: told, value, ..
        } if *told == name => Some(value),
        _ => None,
    });
    let texts = attributes.filter_map(|value| match value {
        AttributeValue::Text(text) => Some(text.clone()),
        AttributeValue::Bool(is_so) => Some(is_so.to_string()),
        AttributeValue::Int(number) => Some(number.to_string()),
        _ => None,
    });
    texts.collect()
}

/// Draws `dom` and runs its tasks until nothing moves any more.
///
/// # Panics
/// When it never does.
pub fn settle(dom: &mut VirtualDom) {
    for _ in 0..ROUNDS {
        let mut context = Context::from_waker(Waker::noop());
        if pin!(dom.wait_for_work()).poll(&mut context).is_pending() {
            return;
        }
        dom.render_immediate_to_vec();
    }
    panic!("the app never comes to rest");
}
