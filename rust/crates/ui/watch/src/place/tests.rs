/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 20:41:46.580440
+ Revised: 	2026/12/27 20:41:46.580440
*/

//! A place whose choices are put away before the server has answered.

use dioxus::core::current_scope_id;
use dioxus::prelude::*;
use renar_model_api::WatchScreen;
use renar_platform_api::{Part, Watch};
use renar_ui_shared::testing::{settle, use_app};

use super::Choosing;
use crate::Place;

/// The place, with a tile that is pressed as soon as it is drawn and gone right after.
#[component]
fn Chosen() -> Element {
    let mut shows_tile = use_signal(|| true);
    let choosing = Choosing {
        entry: 1,
        watch: Watch::Of(Part::Whole),
        shown: use_signal(Place::default),
        stored: use_signal(Place::default),
        saving: use_signal(|| false),
        services: use_signal(|| None),
        onsaved: use_callback(|_| {}),
        scope: use_hook(current_scope_id),
    };
    let mut seen = use_context::<Signal<Option<Choosing>>>();
    use_hook(|| seen.set(Some(choosing)));
    rsx! {
        if shows_tile() {
            Tile { choosing, onpressed: move |()| shows_tile.set(false) }
        }
    }
}

#[component]
fn Tile(choosing: Choosing, onpressed: EventHandler) -> Element {
    use_hook(|| {
        choosing.pick_screen(WatchScreen::ALL[0]);
        onpressed.call(());
    });
    rsx! {}
}

/// It stayed "saving" for good, and nothing pressed later was sent.
#[test]
fn a_save_ends_after_the_tile_that_started_it_is_gone() {
    fn app() -> Element {
        use_app();
        use_context_provider(|| Signal::new(None::<Choosing>));
        rsx! { Chosen {} }
    }
    let mut dom = VirtualDom::new(app);
    dom.rebuild_in_place();
    settle(&mut dom);
    dom.in_scope(ScopeId::APP, || {
        let seen = consume_context::<Signal<Option<Choosing>>>();
        let choosing = seen.peek().expect("the place was drawn");
        assert!(!*choosing.saving.peek());
    });
}
