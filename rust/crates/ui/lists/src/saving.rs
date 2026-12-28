/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:32.148203
+ Revised: 	2026/12/28 05:51:20.701291
*/

//! Sending what the reader changed, one thing at a time.

use dioxus::core::{Runtime, ScopeId, current_scope_id};
use dioxus::prelude::*;
use renar_platform_api::ApiError;
use renar_ui_shared::{Toasts, Turns, Words, outlive};

/// Sends one change at a time: a press while the last one is on its way does nothing, so nothing is sent twice.
#[derive(Clone, Copy, PartialEq)]
pub struct Saving {
    busy: Signal<bool>,
    /// The component that asks. A row that is redrawn meanwhile doesn't take the answer with it.
    scope: ScopeId,
}

/// Nothing on its way yet.
pub fn use_saving() -> Saving {
    let busy = use_signal(|| false);
    let scope = use_hook(current_scope_id);
    Saving { busy, scope }
}

impl Saving {
    /// Whether a change is on its way; the caller is redrawn when it changes.
    pub fn busy(self) -> bool {
        *self.busy.read()
    }

    /// Runs `work`, then `done` with its answer if the screen is still there. A failure is said to the reader.
    pub fn run<T: 'static>(
        mut self,
        work: impl Future<Output = Result<T, ApiError>> + 'static,
        done: impl FnOnce(T) + 'static,
    ) {
        if *self.busy.peek() {
            return;
        }
        self.busy.set(true);
        let answer = told(work);
        self.stay(async move {
            let answer = answer.await;
            self.busy.set(false);
            if let Some(answer) = answer {
                done(answer);
            }
        });
    }

    /// Runs `work` for as long as the screen is there.
    pub fn stay(self, work: impl Future<Output = ()> + 'static) {
        Runtime::current().in_scope(self.scope, || {
            spawn(work);
        });
    }
}

/// Runs `work` to its end even if the screen closes, and says it when it fails. `None` then.
pub fn told<T: 'static>(
    work: impl Future<Output = Result<T, ApiError>> + 'static,
) -> impl Future<Output = Option<T>> {
    let answer = outlive(heard(work));
    async { answer.await.flatten() }
}

/// As [`told`], after everything asked for in `turns` before it.
pub fn told_in_turn<T, W>(turns: &Turns, work: W) -> impl Future<Output = Option<T>> + use<T, W>
where
    T: 'static,
    W: Future<Output = Result<T, ApiError>> + 'static,
{
    let answer = turns.outlive(heard(work));
    async { answer.await.flatten() }
}

async fn heard<T>(work: impl Future<Output = Result<T, ApiError>>) -> Option<T> {
    let failed = |error: &ApiError| {
        if !is_over(error) {
            consume_context::<Toasts>().complain(consume_context::<Words>().error(error));
        }
    };
    work.await.inspect_err(failed).ok()
}

/// Whether `error` ended the session, or belongs to one that had ended: there is nothing to show then.
#[must_use]
pub fn is_over(error: &ApiError) -> bool {
    matches!(error, ApiError::SessionOver) || renar_ui_auth::ended(error)
}
