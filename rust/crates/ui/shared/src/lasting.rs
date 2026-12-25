/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:34.827615
+ Revised: 	2026/12/25 14:19:36.737273
*/

//! Work that goes on after the screen that asked for it has closed, and screens that hear when they are open again.

use dioxus::core::{Runtime, ScopeId};
use dioxus::prelude::*;
use tokio::sync::oneshot;

use crate::{Nav, Screen};

/// Runs `work` to its end wherever the reader goes meanwhile: closing a dialog doesn't take back what it sent. The
/// answer is there for whoever still waits for it. `work` finds the app's context, and must not touch a signal of the
/// component that asks, which may be gone by then.
pub fn outlive<T: 'static>(
    work: impl Future<Output = T> + 'static,
) -> impl Future<Output = Option<T>> {
    let (done, answer) = oneshot::channel();
    let runtime = Runtime::current();
    runtime.in_scope(app(&runtime), || {
        spawn(async move {
            // nobody waits for it any more when the screen has closed
            drop(done.send(work.await));
        });
    });
    async { answer.await.ok() }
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
