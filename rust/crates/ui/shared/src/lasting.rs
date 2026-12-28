/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:34.827615
+ Revised: 	2026/12/28 08:39:24.832503
*/

//! Work that goes on after the screen that asked for it has closed, and screens that hear when they are open again.

use std::rc::Rc;

use dioxus::core::{Runtime, ScopeId, Task};
use dioxus::prelude::*;
use tokio::sync::{Mutex, oneshot};

use crate::{Nav, Screen, unsent};

/// Runs `work` for as long as the component `scope` is there, also when the part of it that asks goes earlier.
/// `Runtime::spawn` alone doesn't end it with the component: it would go on over signals that are gone.
pub fn spawn_in(scope: ScopeId, work: impl Future<Output = ()> + 'static) -> Task {
    Runtime::current().in_scope(scope, || spawn(work))
}

/// Runs `work` to its end wherever the reader goes meanwhile: closing a dialog doesn't take back what it sent. The
/// answer is there for whoever still waits for it. `work` finds the app's context, and must not touch a signal of the
/// component that asks, which may be gone by then.
pub fn outlive<T: 'static>(
    work: impl Future<Output = T> + 'static,
) -> impl Future<Output = Option<T>> {
    outlive_or(work, drop) // nobody waits for it any more when the screen has closed
}

/// As [`outlive`], with `unheard` for an answer nobody waits for any more: a failure is told even so.
pub fn outlive_or<T: 'static>(
    work: impl Future<Output = T> + 'static,
    unheard: impl FnOnce(T) + 'static,
) -> impl Future<Output = Option<T>> {
    let (done, answer) = oneshot::channel();
    // boxed: each layer of work around it would hold it whole, twice, on the stack
    let work = Box::pin(work);
    spawn_in(app(&Runtime::current()), async move {
        if let Err(answer) = done.send(work.await) {
            unheard(answer);
        }
    });
    async { answer.await.ok() }
}

/// Work that [outlives](outlive) the screen, one piece at a time in the order it was asked for. The app and the session
/// wait for it before they end ([`crate::Unsent`]).
#[derive(Clone, Default)]
pub struct Turns(Rc<Mutex<()>>);

impl Turns {
    /// Runs `work` as [`outlive`] does, once everything asked for before it has ended.
    pub fn outlive<T, W>(&self, work: W) -> impl Future<Output = Option<T>> + use<T, W>
    where
        T: 'static,
        W: Future<Output = T> + 'static,
    {
        self.outlive_or(work, drop)
    }

    /// Waits until everything asked for so far has ended.
    pub(crate) async fn ended(&self) {
        drop(self.0.lock().await);
    }

    /// Runs `work` as [`outlive_or`] does, once everything asked for before it has ended.
    pub fn outlive_or<T, W, U>(
        &self,
        work: W,
        unheard: U,
    ) -> impl Future<Output = Option<T>> + use<T, W, U>
    where
        T: 'static,
        W: Future<Output = T> + 'static,
        U: FnOnce(T) + 'static,
    {
        let (turns, held) = (self.0.clone(), unsent().hold());
        let work = Box::pin(work);
        let work = async move {
            let _held = held;
            let _turn = turns.lock().await;
            work.await
        };
        outlive_or(work, unheard)
    }
}

/// The scope that holds the app's own state, which every screen is drawn under.
fn app(runtime: &Runtime) -> ScopeId {
    let mut scope = runtime.current_scope_id();
    while runtime.has_context::<Nav>(scope).is_none() {
        let Some(parent) = runtime.parent_scope(scope) else {
            break;
        };
        scope = parent;
    }
    scope
}

/// Whether `screen` is the open one; screens stay built under the others.
#[must_use]
pub fn use_is_open(screen: Screen) -> Memo<bool> {
    let nav = use_context::<Nav>();
    use_memo(move || {
        let layers = nav.layers();
        layers
            .iter()
            .any(|layer| layer.open && layer.screen == screen)
    })
}

/// Runs `returned` each time `screen` is the open one again: it stays built under the others, so what they changed has
/// to be asked for.
pub fn use_return(screen: Screen, mut returned: impl FnMut() + 'static) {
    let open = use_is_open(screen);
    let mut was = use_hook(|| CopyValue::new(true));
    use_effect(move || {
        let is = open();
        let before = was.replace(is);
        if is && !before {
            returned();
        }
    });
}

#[cfg(test)]
mod tests {
    use std::cell::{Cell, RefCell};
    use std::rc::Rc;

    use dioxus::core::current_scope_id;
    use dioxus::prelude::*;

    use tokio::sync::oneshot;

    use super::{Turns, outlive_or, spawn_in};
    use crate::testing::{settle, use_app};

    /// A section with work that never ends by itself, which holds `alive` meanwhile.
    #[component]
    fn Section() -> Element {
        let alive = use_context::<Rc<Cell<bool>>>();
        use_hook(|| {
            let held = Held(alive);
            spawn_in(current_scope_id(), async move {
                let _held = held;
                std::future::pending::<()>().await;
            });
        });
        rsx! {}
    }

    struct Held(Rc<Cell<bool>>);

    impl Drop for Held {
        fn drop(&mut self) {
            self.0.set(false);
        }
    }

    #[test]
    fn work_ends_with_the_component_it_runs_in() {
        fn app() -> Element {
            let open = use_context_provider(|| Signal::new(true));
            rsx! {
                if open() {
                    Section {}
                }
            }
        }
        let alive = Rc::new(Cell::new(true));
        let mut dom = VirtualDom::new(app).with_root_context(alive.clone());
        dom.rebuild_in_place();
        assert!(alive.get());
        dom.in_scope(ScopeId::APP, || {
            consume_context::<Signal<bool>>().set(false);
        });
        dom.render_immediate_to_vec();
        assert!(!alive.get());
    }

    fn dom() -> VirtualDom {
        fn app() -> Element {
            use_app();
            rsx! {}
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        dom
    }

    #[test]
    fn what_was_asked_for_first_ends_first() {
        let mut dom = dom();
        let done = Rc::new(RefCell::new(Vec::new()));
        let (answer, answered) = oneshot::channel::<()>();
        dom.in_scope(ScopeId::APP, || {
            let turns = Turns::default();
            let (first, second) = (done.clone(), done.clone());
            drop(turns.outlive(async move {
                answered.await.expect("an answer");
                first.borrow_mut().push(1);
            }));
            drop(turns.outlive(async move { second.borrow_mut().push(2) }));
        });
        settle(&mut dom);
        assert!(done.borrow().is_empty(), "the second waits for the first");
        answer.send(()).expect("somebody waits");
        settle(&mut dom);
        assert_eq!(*done.borrow(), [1, 2], "also when nobody waits for either");
    }

    #[test]
    fn an_answer_is_unheard_only_when_nobody_waits_for_it() {
        let mut dom = dom();
        let said = Rc::new(RefCell::new(Vec::new()));
        let run = |text: &'static str| {
            let unheard = said.clone();
            outlive_or(std::future::ready(text), move |text| {
                unheard.borrow_mut().push(text);
            })
        };
        dom.in_scope(ScopeId::APP, || {
            drop(run("left"));
            let heard = run("heard");
            spawn(async move {
                assert_eq!(heard.await, Some("heard"));
            });
        });
        settle(&mut dom);
        assert_eq!(*said.borrow(), ["left"]);
    }
}
