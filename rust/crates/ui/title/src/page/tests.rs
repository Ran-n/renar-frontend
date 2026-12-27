/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 20:41:46.815453
+ Revised: 	2026/12/27 20:41:46.815453
*/

//! What each screen of a title loads again when anything may have changed.

use dioxus::prelude::*;
use renar_model_api::Kind;
use renar_ui_shared::testing::{settle, use_app};
use renar_ui_shared::{Change, Changes, Opening};

use super::{Loads, Page, use_page};

#[component]
fn Series(loads: Loads) -> Element {
    let series = Opening {
        kind: Kind::TvShow,
        title_id: Some(1),
        name: "Winter Meridian".into(),
        poster: None,
        entry: None,
        isbn: None,
    };
    let page = use_page(&series, None);
    let mut seen = use_context::<Signal<Option<Page>>>();
    use_hook(|| {
        seen.set(Some(page));
        match loads {
            Loads::Page => page.load(),
            Loads::Episode => page.load_episode(),
            Loads::Whole => page.load_whole(),
        }
    });
    rsx! {}
}

/// The seasons asked for once a screen that began with `loads` has loaded again.
fn seasons_after_a_change(loads: Loads) -> Vec<i32> {
    fn app(loads: Loads) -> Element {
        use_app();
        use_context_provider(|| Signal::new(None::<Page>));
        rsx! { Series { loads } }
    }
    let mut dom = VirtualDom::new_with_props(app, loads);
    dom.rebuild_in_place();
    settle(&mut dom);
    dom.in_scope(ScopeId::APP, || {
        consume_context::<Changes>().note(Change::Everything);
    });
    settle(&mut dom);
    dom.in_scope(ScopeId::APP, || {
        let seen = consume_context::<Signal<Option<Page>>>();
        let page = seen.peek().expect("the page was drawn");
        assert_eq!(*page.load.peek(), 2, "it loaded again");
        page.seasons.peek().keys().copied().collect()
    })
}

/// The grid asks for the seasons the catalog names, which are none here. A page guesses the first one.
#[test]
fn a_change_loads_again_what_the_screen_began_with() {
    assert_eq!(seasons_after_a_change(Loads::Page), [1]);
    assert_eq!(seasons_after_a_change(Loads::Whole), [0; 0]);
}
