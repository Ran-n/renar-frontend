/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 05:51:10.471058
+ Revised: 	2026/12/28 07:56:19.164279
*/

//! What is written to an entry of the library goes in one order, whichever screen it comes from: two marks or ratings
//! pressed quickly end on the later one, on the server and on screen. Every screen is then told how the entry is.

use std::cell::{Cell, RefCell};
use std::collections::HashMap;
use std::rc::Rc;

use dioxus::core::{provide_root_context, try_consume_context};
use dioxus::prelude::*;
use renar_model_api::Entry;
use renar_platform_api::{Api, ApiError};
use tokio::sync::oneshot;

use crate::{Change, Changes, Turns};

/// The writes of one entry.
#[derive(Default)]
struct Line {
    turns: Turns,
    /// How many haven't begun.
    waiting: Cell<u32>,
    /// The screens don't know yet what the last ones changed.
    owed: Cell<bool>,
}

/// The entries with something on its way.
#[derive(Clone, Default)]
struct Lines(Rc<RefCell<HashMap<i64, Rc<Line>>>>);

fn line_of(entry: i64) -> Rc<Line> {
    let Lines(lines) =
        try_consume_context().unwrap_or_else(|| provide_root_context(Lines::default()));
    let mut lines = lines.borrow_mut();
    lines.retain(|_, line| Rc::strong_count(line) > 1); // nothing on its way
    lines.entry(entry).or_default().clone()
}

/// Runs `write` on `entry` after what was asked of it before, to its end also when the screen that asks closes, and
/// answers what it answered. Every screen is then told: `found` finds the entry in the answer, and without one it is
/// read again, once for several writes in a row.
///
/// # Errors
/// What `write` failed with.
pub fn write_entry<T, W>(
    entry: i64,
    write: W,
    found: fn(&T) -> Option<&Entry>,
) -> impl Future<Output = Result<T, ApiError>> + use<T, W>
where
    T: 'static,
    W: Future<Output = Result<T, ApiError>> + 'static,
{
    let (api, changes) = (consume_context::<Api>(), consume_context::<Changes>());
    let line = line_of(entry);
    line.waiting.set(line.waiting.get() + 1);
    let (told, answer) = oneshot::channel();
    let (turns, write) = (line.turns.clone(), Box::pin(write));
    drop(turns.outlive(async move {
        line.waiting.set(line.waiting.get() - 1);
        let done = write.await;
        match done.as_ref().map(found) {
            Ok(Some(entry)) => {
                line.owed.set(false);
                changes.note(Change::Entry(Box::new(entry.clone())));
            }
            Ok(None) => line.owed.set(true),
            Err(_) => {}
        }
        drop(told.send(done)); // nobody waits any more when the screen is gone
        // the next one is about to change it again, and tells for both
        if line.waiting.get() == 0 && line.owed.replace(false) {
            tell(&api, changes, entry).await;
        }
    }));
    async { answer.await.unwrap_or(Err(ApiError::SessionOver)) }
}

/// Takes `entry` out of the library with `removing`, after what was asked of it before: a mark that came later than the
/// removal would fail, and one answered later would bring the entry back on screen. `removing` answers whether it is
/// gone, and tells the screens itself.
pub(crate) fn end_entry(
    entry: i64,
    removing: impl Future<Output = bool> + 'static,
) -> impl Future<Output = Option<()>> {
    let line = line_of(entry);
    let (turns, removing) = (line.turns.clone(), Box::pin(removing));
    line.waiting.set(line.waiting.get() + 1);
    let api = consume_context::<Api>();
    turns.outlive(async move {
        line.waiting.set(line.waiting.get() - 1);
        let is_gone = removing.await;
        let is_owed = line.waiting.get() == 0 && line.owed.replace(false);
        if is_owed && !is_gone {
            tell(&api, consume_context(), entry).await;
        }
    })
}

async fn tell(api: &Api, changes: Changes, entry: i64) {
    match api.entry(entry).await {
        Ok(entry) => changes.note(Change::Entry(Box::new(entry))),
        Err(error) => {
            tracing::warn!(%error, "the changed entry couldn't be read for the other screens");
        }
    }
}

#[cfg(test)]
mod tests {
    use std::cell::RefCell;
    use std::rc::Rc;

    use dioxus::prelude::*;
    use renar_platform_api::ApiError;
    use tokio::sync::oneshot;

    use super::{end_entry, write_entry};
    use crate::testing::{settle, use_app};

    fn dom() -> VirtualDom {
        fn app() -> Element {
            use_app();
            rsx! {}
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        dom
    }

    type Log = Rc<RefCell<Vec<&'static str>>>;

    /// Writes `what` to `entry`, which the server takes when `answered` says so.
    fn write(log: &Log, entry: i64, what: &'static str, answered: oneshot::Receiver<()>) {
        let (sent, heard) = (log.clone(), log.clone());
        let written = write_entry(
            entry,
            async move {
                sent.borrow_mut().push(what);
                answered.await.expect("an answer");
                Ok(what)
            },
            |_| None,
        );
        spawn(async move {
            let answer: Result<_, ApiError> = written.await;
            heard.borrow_mut().push(answer.expect("written"));
        });
    }

    #[test]
    fn a_second_rating_waits_for_the_first_and_another_entry_s_doesn_t() {
        let (mut dom, log) = (dom(), Log::default());
        let (first, one) = oneshot::channel();
        let (second, two) = oneshot::channel();
        let (_third, three) = oneshot::channel();
        dom.in_scope(ScopeId::APP, || {
            write(&log, 1, "older", one);
            write(&log, 1, "newer", two);
            write(&log, 2, "other", three);
        });
        settle(&mut dom);
        assert_eq!(*log.borrow(), ["older", "other"], "one at a time");
        first.send(()).expect("it waits");
        settle(&mut dom);
        assert!(log.borrow().contains(&"newer"), "once the first is there");
        second.send(()).expect("it waits");
        settle(&mut dom);
        assert_eq!(log.borrow().last(), Some(&"newer"));
        assert_eq!(log.borrow().len(), 5);
    }

    #[test]
    fn an_entry_goes_after_the_marks_given_before() {
        let (mut dom, log) = (dom(), Log::default());
        let (first, one) = oneshot::channel();
        dom.in_scope(ScopeId::APP, || {
            write(&log, 1, "mark", one);
            let went = log.clone();
            let removing = async move {
                went.borrow_mut().push("gone");
                true
            };
            drop(end_entry(1, removing));
        });
        settle(&mut dom);
        assert_eq!(*log.borrow(), ["mark"]);
        first.send(()).expect("it waits");
        settle(&mut dom);
        assert!(log.borrow().contains(&"gone"));
    }
}
