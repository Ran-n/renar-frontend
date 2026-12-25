/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.089869
+ Revised: 	2026/12/25 10:20:10.346230
*/

//! Work that belongs to a whole section and not to the button that started it.

use dioxus::core::{Runtime, ScopeId, Task, current_scope_id, spawn_forever};
use dioxus::prelude::*;
use renar_model_api::{Entry, EntryChange};
use renar_platform_api::{Api, ApiError};
use renar_ui_shared::{Change, Changes};
use renar_ui_watch::complain;
use tokio::sync::oneshot;

/// Runs `work` to its end even when the screen that waits for it closes meanwhile: what the reader sent is sent.
/// `None` only when the app itself is closing.
pub async fn see_through<T: 'static>(work: impl Future<Output = T> + 'static) -> Option<T> {
    let (done, answer) = oneshot::channel();
    spawn_forever(async move {
        drop(done.send(work.await)); // nobody waits any more when the screen is gone
    });
    answer.await.ok()
}

/// The section work runs in. A row's own tasks end when the row is drawn again without it; the section's don't.
#[derive(Clone, Copy, PartialEq)]
pub struct Home {
    scope: ScopeId,
    busy: Signal<bool>,
}

/// The component that calls it is the section.
#[must_use]
pub fn use_home() -> Home {
    let busy = use_signal(|| false);
    use_hook(|| Home {
        scope: current_scope_id(),
        busy,
    })
}

impl Home {
    /// Starts `work`, which ends with the section.
    pub fn run(self, work: impl Future<Output = ()> + 'static) -> Task {
        Runtime::current().spawn(self.scope, work)
    }

    /// Sends one thing at a time: a second press while the first is on its way does nothing. A failure is told, and
    /// only a success goes on to `then`.
    pub fn once<T, F>(mut self, send: impl FnOnce(Api) -> F, then: impl FnOnce(T) + 'static)
    where
        T: 'static,
        F: Future<Output = Result<T, ApiError>> + 'static,
    {
        if *self.busy.peek() {
            return;
        }
        self.busy.set(true);
        let sending = send(consume_context::<Api>());
        self.run(async move {
            let answer = see_through(sending).await;
            self.busy.set(false);
            match answer {
                Some(Ok(answer)) => then(answer),
                Some(Err(error)) => complain(&error, None),
                None => {}
            }
        });
    }

    /// Whether something is on its way; the caller is redrawn when it changes.
    #[must_use]
    pub fn is_busy(self) -> bool {
        *self.busy.read()
    }
}

/// Changes the library entry `entry` and tells every screen how it is now, whether or not the one that asked is still
/// there.
///
/// # Errors
/// What the server or the way to it failed with.
pub async fn save_entry(entry: i64, change: EntryChange) -> Result<Entry, ApiError> {
    let (api, changes) = (consume_context::<Api>(), consume_context::<Changes>());
    let saved = see_through(async move {
        let saved = api.change_entry(entry, &change).await;
        if let Ok(entry) = &saved {
            changes.note(Change::Entry(Box::new(entry.clone())));
        }
        saved
    });
    saved.await.unwrap_or(Err(ApiError::SessionOver))
}
