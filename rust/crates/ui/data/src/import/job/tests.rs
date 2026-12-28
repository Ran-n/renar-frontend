/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 20:41:46.694058
+ Revised: 	2026/12/28 05:51:18.717221
*/

//! An import that is asked for again from a part of its screen, and one that ends when its screen is closed.

use dioxus::prelude::*;
use renar_model_api::ImportStatus;
use renar_platform_settings::Settings;
use renar_ui_shared::Toasts;
use renar_ui_shared::testing::{settle, use_app};

use super::super::state::{Line, Offered, Phase};
use super::{Job, run, use_job};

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

fn app() -> Element {
    use_app();
    use_context_provider(Settings::default);
    use_context_provider(|| Signal::new(None::<Job>));
    let shown = use_context_provider(|| Shown(Signal::new(true)));
    rsx! {
        if (shown.0)() {
            Import {}
        }
    }
}

/// Whether the screen is there.
#[derive(Clone, Copy)]
struct Shown(Signal<bool>);

fn dom() -> VirtualDom {
    let mut dom = VirtualDom::new(app);
    dom.rebuild_in_place();
    settle(&mut dom);
    dom
}

fn job() -> Job {
    let seen = consume_context::<Signal<Option<Job>>>();
    let job = *seen.peek();
    job.expect("the screen was drawn")
}

/// Leaves the screen, or returns to it.
fn turn(dom: &mut VirtualDom) {
    dom.in_scope(ScopeId::APP, || consume_context::<Shown>().0.toggle());
    settle(dom);
}

/// What the server says at the end.
fn ended(error: Option<&str>) -> ImportStatus {
    ImportStatus {
        stage: "Done".into(),
        finished: true,
        error: error.map(str::to_owned),
        summary: None,
        done: 0,
        total: 0,
        kind: Some("renar".into()),
    }
}

#[test]
fn trying_again_goes_on_after_its_button_is_gone() {
    let dom = dom();
    dom.in_scope(ScopeId::APP, || {
        let offered = job().offered;
        let offered = offered.peek();
        assert!(matches!(*offered, Offered::Failed(_)), "{offered:?}");
    });
}

#[test]
fn an_import_that_ends_with_its_screen_closed_is_told_once() {
    let mut dom = dom();
    dom.in_scope(ScopeId::APP, || job().phase.set(Phase::Sending));
    turn(&mut dom);
    dom.in_scope(ScopeId::APP, || run(job().finish(ended(None))));
    settle(&mut dom);
    dom.in_scope(ScopeId::APP, || {
        let said = consume_context::<Toasts>().now();
        assert_eq!(said.as_deref(), Some("Import complete"));
    });
    let is_complete = |dom: &VirtualDom| {
        dom.in_scope(ScopeId::APP, || {
            matches!(*job().phase.peek(), Phase::Complete { .. })
        })
    };
    turn(&mut dom);
    assert!(is_complete(&dom), "the numbers are there on returning");
    turn(&mut dom);
    turn(&mut dom);
    assert!(!is_complete(&dom), "and only that time");
}

#[test]
fn an_import_that_fails_with_its_screen_closed_is_told_too() {
    let mut dom = dom();
    turn(&mut dom);
    dom.in_scope(ScopeId::APP, || {
        run(job().finish(ended(Some("broken"))));
    });
    settle(&mut dom);
    dom.in_scope(ScopeId::APP, || {
        let said = consume_context::<Toasts>().now();
        assert!(said.is_some_and(|line| line.starts_with("Import failed")));
        assert!(matches!(*job().line.peek(), Line::Wrong(_)));
    });
}
