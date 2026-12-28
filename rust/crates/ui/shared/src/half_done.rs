/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 05:51:10.513900
+ Revised: 	2026/12/28 05:51:10.513900
*/

//! What the reader has half done in a dialog or a screen that can close at any time: it is there when they return, until
//! the app closes or they sign out. A thing's kind of key says what it is.

use std::cell::RefCell;
use std::rc::Rc;

use dioxus::core::{provide_root_context, try_consume_context};
use dioxus::prelude::*;

/// Everything half done that a `K` tells apart.
pub struct HalfDone<K: 'static, V: 'static>(Rc<RefCell<Vec<(K, V)>>>);

impl<K, V> Clone for HalfDone<K, V> {
    fn clone(&self) -> Self {
        Self(self.0.clone())
    }
}

type Empty = Box<dyn Fn()>;

/// What empties each kind.
#[derive(Clone, Default)]
struct Kinds(Rc<RefCell<Vec<Empty>>>);

fn kinds() -> Kinds {
    try_consume_context().unwrap_or_else(|| provide_root_context(Kinds::default()))
}

/// The app's, whoever asks. Call it inside a component or its work.
#[must_use]
pub fn half_done<K: PartialEq + 'static, V: Clone + PartialEq + 'static>() -> HalfDone<K, V> {
    try_consume_context().unwrap_or_else(|| {
        let new = HalfDone(Rc::default());
        let all = new.clone();
        let empty = move || all.0.borrow_mut().clear();
        kinds().0.borrow_mut().push(Box::new(empty));
        provide_root_context(new)
    })
}

/// The reader signs out: nothing they left half done is kept.
pub fn forget_half_done() {
    for empty in kinds().0.borrow().iter() {
        empty();
    }
}

impl<K: PartialEq, V: Clone + PartialEq> HalfDone<K, V> {
    /// How `key` was left, if it was changed.
    #[must_use]
    pub fn get(&self, key: &K) -> Option<V> {
        let kept = self.0.borrow();
        kept.iter()
            .find(|(other, _)| other == key)
            .map(|(_, value)| value.clone())
    }

    fn keep(&self, key: K, value: V) {
        self.forget(&key);
        self.0.borrow_mut().push((key, value));
    }

    /// `key` is done, or gone.
    pub fn forget(&self, key: &K) {
        self.0.borrow_mut().retain(|(other, _)| other != key);
    }

    /// `key` is done as `sent`; what was changed since stays.
    pub fn done(&self, key: &K, sent: &V) {
        self.0
            .borrow_mut()
            .retain(|(other, value)| other != key || value != sent);
    }
}

/// Keeps what `now` answers under `key` each time it changes, unless it is as it was at first, `original`.
pub fn use_half_done<K, V>(key: K, original: V, mut now: impl FnMut() -> V + 'static)
where
    K: Clone + PartialEq + 'static,
    V: Clone + PartialEq + 'static,
{
    use_effect(move || {
        let (kept, now) = (half_done(), now());
        if now == original {
            kept.forget(&key);
        } else {
            kept.keep(key.clone(), now);
        }
    });
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;

    use super::{HalfDone, forget_half_done, half_done, use_half_done};
    use crate::testing::settle;

    #[component]
    fn Dialog() -> Element {
        let mut text = use_context::<Signal<String>>();
        use_hook(|| text.set(half_done().get(&1).unwrap_or_default()));
        use_half_done(1, String::new(), move || text.cloned());
        rsx! {}
    }

    fn app() -> Element {
        use_context_provider(|| Signal::new(String::new()));
        let shown = use_context_provider(|| Signal::new(true));
        rsx! {
            if shown() {
                Dialog {}
            }
        }
    }

    fn write(dom: &mut VirtualDom, text: &str) {
        dom.in_scope(ScopeId::APP, || {
            consume_context::<Signal<String>>().set(text.to_owned());
        });
        settle(dom);
    }

    fn kept(dom: &VirtualDom) -> (HalfDone<i32, String>, Option<String>) {
        dom.in_scope(ScopeId::APP, || {
            let all = half_done::<i32, String>();
            let one = all.get(&1);
            (all, one)
        })
    }

    #[test]
    fn what_was_half_written_is_there_when_the_dialog_opens_again() {
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        write(&mut dom, "half");
        for shown in [false, true] {
            dom.in_scope(ScopeId::APP, || {
                consume_context::<Signal<bool>>().set(shown);
            });
            settle(&mut dom);
        }
        let text = dom.in_scope(ScopeId::APP, || {
            consume_context::<Signal<String>>().peek().clone()
        });
        assert_eq!(text, "half");
        write(&mut dom, "");
        assert_eq!(kept(&dom).1, None, "back to how it was: nothing to keep");
    }

    #[test]
    fn what_was_sent_or_left_by_signing_out_is_forgotten() {
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        write(&mut dom, "one, and more");
        let (all, _) = kept(&dom);
        all.done(&1, &"one".to_owned());
        assert!(all.get(&1).is_some());
        all.done(&1, &"one, and more".to_owned());
        assert!(all.get(&1).is_none());
        write(&mut dom, "two");
        assert!(all.get(&1).is_some());
        dom.in_scope(ScopeId::APP, forget_half_done);
        assert!(all.get(&1).is_none(), "signed out");
    }
}
