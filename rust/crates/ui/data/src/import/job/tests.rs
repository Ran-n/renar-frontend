/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 20:41:46.694058
+ Revised: 	2026/12/27 20:41:46.694058
*/

//! An import that is asked for again from a part of its screen.

use dioxus::prelude::*;
use renar_ui_shared::testing::{settle, use_app};

use super::super::state::Offered;
use super::{Job, use_job};

/// The screen, with a "Try again" that is pressed as soon as it is drawn and gone right after.
#[component]
fn Import() -> Element {
    let mut shows_retry = use_signal(|| true);
    let job = use_job();
    let mut seen = use_context::<Signal<Option<Job>>>();
    use_hook(|| seen.set(Some(job)));
    rsx! {
        if shows_retry() {
            Again { job, onpressed: move |()| shows_retry.set(false) }
        }
    }
}

#[component]
fn Again(job: Job, onpressed: EventHandler) -> Element {
    use_hook(|| {
        spawn(async move {
            job.load();
            onpressed.call(());
        });
    });
    rsx! {}
}

#[test]
fn trying_again_goes_on_after_its_button_is_gone() {
    fn app() -> Element {
        use_app();
        use_context_provider(|| Signal::new(None::<Job>));
        rsx! { Import {} }
    }
    let mut dom = VirtualDom::new(app);
    dom.rebuild_in_place();
    settle(&mut dom);
    dom.in_scope(ScopeId::APP, || {
        let seen = consume_context::<Signal<Option<Job>>>();
        let job = seen.peek().expect("the screen was drawn");
        let offered = job.offered.peek();
        assert!(matches!(*offered, Offered::Failed(_)), "{offered:?}");
    });
}
