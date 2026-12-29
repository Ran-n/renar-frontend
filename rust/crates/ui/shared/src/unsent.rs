/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 05:51:10.597242
+ Revised: 	2026/12/29 21:51:38.518259
*/

//! What the reader did that isn't on the server yet: work that has to end before the app closes, updates itself or signs
//! out, and fields and taps that send only after a while. Whoever ends the app or the session asks here first
//! ([`Unsent::settle`]). The requests on their way are counted by [`Api`] itself.

use std::cell::{Cell, RefCell};
use std::rc::Rc;
use std::time::Duration;

use dioxus::core::{provide_root_context, try_consume_context};
use dioxus::prelude::*;
use renar_platform_api::Api;
use renar_platform_time::TimerInstant as Instant;

/// How often it is looked whether everything is sent.
const LOOK: Duration = Duration::from_millis(50);
/// What the first round's answers leave to be sent goes in a second one, and nothing after that: a save that keeps
/// failing would never end.
const ROUNDS: u32 = 2;

/// When a sender is called.
#[derive(Clone, Copy, PartialEq)]
enum Due {
    /// Whenever what is kept back should go: it may go on being used afterwards.
    Now,
    /// Only when the app or the session ends.
    AtTheEnd,
}

#[derive(Default)]
struct Inner {
    held: Cell<u32>,
    /// What sends at once the work each part of the screens still keeps back, by its number.
    senders: RefCell<Vec<(u32, Due, Callback)>>,
    next: Cell<u32>,
}

/// The register, one for the whole app.
#[derive(Clone, Default)]
pub struct Unsent(Rc<Inner>);

/// Work that must not be lost, until it is dropped.
pub struct Held(Rc<Inner>);

impl Drop for Held {
    fn drop(&mut self) {
        self.0.held.set(self.0.held.get() - 1);
    }
}

/// The app's register, whoever asks. Call it inside a component or its work.
#[must_use]
pub fn unsent() -> Unsent {
    try_consume_context().unwrap_or_else(|| provide_root_context(Unsent::default()))
}

/// Has `send` called when what is kept back should go: the app or the session is about to end, or the page is hidden,
/// for as long as the caller is drawn. It starts what it has to send, and [holds](Unsent::hold) it until it is there.
pub fn use_unsent(send: impl FnMut(()) + 'static) {
    use_sender(Due::Now, send);
}

/// Has `end` called only when the app or the session is about to end, for work that would be wrong while the reader
/// stays: a page that is only hidden comes back.
pub fn use_at_the_end(end: impl FnMut(()) + 'static) {
    use_sender(Due::AtTheEnd, end);
}

fn use_sender(due: Due, send: impl FnMut(()) + 'static) {
    let send = use_callback(send);
    let mine = use_hook(|| {
        let unsent = unsent();
        let number = unsent.add(due, send);
        (unsent, number)
    });
    use_drop(move || mine.0.remove(mine.1));
}

impl Unsent {
    fn add(&self, due: Due, send: Callback) -> u32 {
        let number = self.0.next.get();
        self.0.next.set(number + 1);
        self.0.senders.borrow_mut().push((number, due, send));
        number
    }

    fn remove(&self, number: u32) {
        self.0
            .senders
            .borrow_mut()
            .retain(|(other, ..)| *other != number);
    }

    /// Counts a piece of work as unsent until the answer is dropped.
    #[must_use]
    pub fn hold(&self) -> Held {
        self.0.held.set(self.0.held.get() + 1);
        Held(self.0.clone())
    }

    /// Sends now what the screens keep back, leaving them as they are.
    pub fn send(&self) {
        self.call(|due| due == Due::Now);
    }

    /// The app or the session ends: sends what is kept back and does what is only done then.
    pub fn end(&self) {
        self.call(|_| true);
    }

    fn call(&self, asked: impl Fn(Due) -> bool) {
        let senders: Vec<_> = {
            let all = self.0.senders.borrow();
            all.iter()
                .filter(|one| asked(one.1))
                .map(|one| one.2)
                .collect()
        };
        for send in senders {
            send.call(());
        }
    }

    /// Whether something is still on its way.
    #[must_use]
    pub fn is_waiting(&self, api: &Api) -> bool {
        self.0.held.get() > 0 || api.writes_under_way() > 0
    }

    /// Sends all there is and waits for it, at most `limit`.
    pub async fn settle(&self, api: &Api, limit: Duration) {
        let end = Instant::now() + limit;
        for _ in 0..ROUNDS {
            self.end();
            self.quiet(api, end).await;
        }
    }

    async fn quiet(&self, api: &Api, end: Instant) {
        while self.is_waiting(api) {
            if Instant::now() >= end {
                let (held, writes) = (self.0.held.get(), api.writes_under_way());
                tracing::warn!(held, writes, "not waiting longer for what is being saved");
                return;
            }
            renar_platform_time::sleep(LOOK).await;
        }
    }
}

#[cfg(test)]
mod tests {
    use std::time::Duration;

    use dioxus::prelude::*;
    use renar_platform_api::Api;

    use super::{Unsent, unsent, use_at_the_end, use_unsent};
    use crate::testing::{settle, use_app};
    use crate::{Turns, outlive};

    /// A field with something typed in it, which is sent once.
    #[component]
    fn Typed() -> Element {
        let mut left = use_signal(|| true);
        let mut sent = use_context::<Signal<u32>>();
        use_unsent(move |()| {
            if left.replace(false) {
                let held = unsent().hold();
                drop(outlive(async move {
                    sent += 1;
                    drop(held);
                }));
            }
        });
        rsx! {}
    }

    fn dom() -> VirtualDom {
        fn app() -> Element {
            use_app();
            use_context_provider(|| Signal::new(0_u32));
            let shown = use_context_provider(|| Signal::new(true));
            rsx! {
                if shown() {
                    Typed {}
                }
            }
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        dom
    }

    fn sent(dom: &VirtualDom) -> u32 {
        dom.in_scope(ScopeId::APP, || *consume_context::<Signal<u32>>().peek())
    }

    #[test]
    fn what_a_field_keeps_back_is_sent_once_and_waited_for() {
        let mut dom = dom();
        let (unsent, api) = dom.in_scope(ScopeId::APP, || (unsent(), consume_context::<Api>()));
        assert!(!unsent.is_waiting(&api));
        dom.in_scope(ScopeId::APP, || unsent.send());
        assert!(unsent.is_waiting(&api), "it is on its way");
        settle(&mut dom);
        assert!(!unsent.is_waiting(&api));
        dom.in_scope(ScopeId::APP, || unsent.send());
        settle(&mut dom);
        assert_eq!(sent(&dom), 1);
    }

    /// A tab that is only hidden must not be treated as closed.
    #[test]
    fn what_is_for_the_end_waits_for_it() {
        #[component]
        fn Ends() -> Element {
            let mut ended = use_context::<Signal<u32>>();
            use_at_the_end(move |()| ended += 1);
            rsx! {}
        }
        fn app() -> Element {
            use_app();
            use_context_provider(|| Signal::new(0_u32));
            rsx! { Ends {} }
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        let unsent = dom.in_scope(ScopeId::APP, unsent);
        dom.in_scope(ScopeId::APP, || unsent.send());
        assert_eq!(sent(&dom), 0);
        dom.in_scope(ScopeId::APP, || unsent.end());
        assert_eq!(sent(&dom), 1);
    }

    #[test]
    fn a_field_that_is_gone_is_not_asked() {
        let mut dom = dom();
        let unsent = dom.in_scope(ScopeId::APP, || {
            consume_context::<Signal<bool>>().set(false);
            unsent()
        });
        settle(&mut dom);
        dom.in_scope(ScopeId::APP, || unsent.send());
        settle(&mut dom);
        assert_eq!(sent(&dom), 0);
    }

    #[test]
    fn what_waits_for_its_turn_is_not_lost_either() {
        let mut dom = dom();
        let (answer, answered) = tokio::sync::oneshot::channel::<()>();
        let (unsent, api) = dom.in_scope(ScopeId::APP, || {
            let turns = Turns::default();
            drop(turns.outlive(answered));
            drop(turns.outlive(async {}));
            (unsent(), consume_context::<Api>())
        });
        settle(&mut dom);
        assert!(unsent.is_waiting(&api));
        answer.send(()).expect("somebody waits");
        settle(&mut dom);
        assert!(!unsent.is_waiting(&api));
    }

    #[tokio::test]
    async fn waiting_ends_at_its_limit() {
        let (unsent, api) = (Unsent::default(), Api::at("nowhere", None));
        let _held = unsent.hold();
        let limit = Duration::from_millis(120);
        let waited = renar_platform_time::timeout(limit * 10, unsent.settle(&api, limit));
        assert!(waited.await.is_ok());
    }
}
