/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 05:51:10.471058
+ Revised: 	2026/12/28 09:28:27.192475
*/

//! What is written to an entry of the library goes in one order, whichever screen it comes from: two marks or ratings
//! pressed quickly end on the later one, on the server and on screen. Every screen is then told how the entry is. Who
//! asks the server about an entry gets no answer older than a write ([`newest`]).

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
    /// How many the server hasn't answered.
    unanswered: Cell<u32>,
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

/// How many writes of each entry the server has answered since the app opened.
#[derive(Clone, Default)]
struct Answered(Rc<RefCell<HashMap<i64, u64>>>);

fn answered() -> Answered {
    try_consume_context().unwrap_or_else(|| provide_root_context(Answered::default()))
}

impl Answered {
    fn of(&self, entry: i64) -> u64 {
        self.0.borrow().get(&entry).copied().unwrap_or_default()
    }

    fn note(&self, entry: i64) {
        *self.0.borrow_mut().entry(entry).or_default() += 1;
    }
}

/// The moment something about an entry is asked of the server.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct AsOf {
    entry: i64,
    writes: u64,
}

impl AsOf {
    /// Now, before the request. Call it inside a component or its work.
    fn now(entry: i64) -> Self {
        let writes = answered().of(entry);
        Self { entry, writes }
    }

    /// Whether the answer still says how the entry is: from no screen was anything written to it since, nor is anything
    /// on its way.
    fn holds(self) -> bool {
        answered().of(self.entry) == self.writes && line_of(self.entry).unanswered.get() == 0
    }
}

/// Waits until everything asked of `entry` so far is on the server, or has failed.
pub async fn written(entry: i64) {
    let line = line_of(entry);
    line.turns.ended().await;
}

/// What `ask` answers about `entry`, asked again when something was written to it meanwhile, on any screen: an answer from
/// before a write would undo it on screen. Each new round takes another write, so it ends. `None` once `is_old` says that
/// nobody wants this answer any more. Call it in the work of a component.
pub async fn newest<T, F>(entry: i64, is_old: impl Fn() -> bool, ask: impl Fn() -> F) -> Option<T>
where
    F: Future<Output = T>,
{
    while !is_old() {
        let asked = AsOf::now(entry);
        let answer = Box::pin(ask()).await;
        if is_old() {
            return None;
        }
        if asked.holds() {
            return Some(answer);
        }
        tracing::debug!("the entry was changed while it was being read: it is read again");
        written(entry).await;
    }
    None
}

/// Whether `error` leaves open what became of the entry: work of two steps may have done the first, and a request
/// without an answer may have arrived. One that is gone, or belongs to a session that ended, isn't asked about.
const fn leaves_doubt(error: &ApiError) -> bool {
    !(error.is_missing() || error.is_signed_out() || matches!(error, ApiError::SessionOver))
}

/// Runs `write` on `entry` after what was asked of it before, to its end also when the screen that asks closes, and
/// answers what it answered. Every screen is then told: `found` finds the entry in the answer, and without one, or when
/// it failed half way, it is read again, once for several writes in a row.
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
    line.unanswered.set(line.unanswered.get() + 1);
    let (told, answer) = oneshot::channel();
    let (turns, write) = (line.turns.clone(), Box::pin(write));
    drop(turns.outlive(async move {
        line.waiting.set(line.waiting.get() - 1);
        let done = write.await;
        line.unanswered.set(line.unanswered.get() - 1);
        answered().note(entry);
        match done.as_ref().map(found) {
            Ok(Some(entry)) => {
                line.owed.set(false);
                changes.note(Change::Entry(Box::new(entry.clone())));
            }
            Ok(None) => line.owed.set(true),
            Err(error) if leaves_doubt(error) => line.owed.set(true),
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
        if removing.await {
            line.owed.set(false); // there is nothing left to tell
        }
        if line.waiting.get() == 0 && line.owed.replace(false) {
            tell(&api, consume_context(), entry).await;
        }
    })
}

async fn tell(api: &Api, changes: Changes, entry: i64) {
    match api.entry(entry).await {
        Ok(entry) => changes.note(Change::Entry(Box::new(entry))),
        Err(error) if error.is_missing() => {} // removed meanwhile, which is told by itself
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

    use super::{AsOf, end_entry, leaves_doubt, write_entry, written};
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
    fn an_answer_is_too_old_when_something_was_written_meanwhile() {
        let (mut dom, log) = (dom(), Log::default());
        let as_of = |dom: &VirtualDom, entry| dom.in_scope(ScopeId::APP, || AsOf::now(entry));
        let holds = |dom: &VirtualDom, asked: AsOf| dom.in_scope(ScopeId::APP, || asked.holds());
        let (answer, answered) = oneshot::channel();
        let (before, other) = (as_of(&dom, 1), as_of(&dom, 2));
        assert!(holds(&dom, before));
        dom.in_scope(ScopeId::APP, || write(&log, 1, "mark", answered));
        let during = as_of(&dom, 1);
        assert!(!holds(&dom, during), "it is still on its way");
        let waited = log.clone();
        dom.in_scope(ScopeId::APP, || {
            spawn(async move {
                written(1).await;
                waited.borrow_mut().push("written");
            });
        });
        settle(&mut dom);
        assert_eq!(*log.borrow(), ["mark"]);
        answer.send(()).expect("it waits");
        settle(&mut dom);
        assert!(log.borrow().contains(&"written"));
        assert!(!holds(&dom, before) && !holds(&dom, during));
        assert!(holds(&dom, as_of(&dom, 1)), "asked afterwards");
        assert!(holds(&dom, other), "another entry's");
    }

    #[test]
    fn a_failure_leaves_doubt_unless_the_entry_or_the_session_is_gone() {
        let refused = |status| ApiError::Refused {
            status,
            detail: String::new(),
        };
        assert!(leaves_doubt(&ApiError::Unreachable) && leaves_doubt(&refused(500)));
        for error in [refused(404), refused(401), ApiError::SessionOver] {
            assert!(!leaves_doubt(&error), "{error}");
        }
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
