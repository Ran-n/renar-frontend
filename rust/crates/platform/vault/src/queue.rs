/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 05:36:15.797925
+ Revised: 	2026/12/28 05:36:15.797925
*/

//! Writes to the store, one after another on a thread of their own: Windows takes about 25 ms to save a secret, longer
//! than a frame of the screen that asks for it. What was asked for first is done first, so a late save never brings back
//! what signing out deleted.

use std::sync::OnceLock;
use std::sync::mpsc::{Sender, channel};
use std::thread::Builder;

type Work = Box<dyn FnOnce() + Send>;

/// The thread, by the way to it. `None` when the system gives none.
struct Queue(Option<Sender<Work>>);

static QUEUE: OnceLock<Queue> = OnceLock::new();

impl Queue {
    fn start() -> Self {
        let (asks, asked) = channel::<Work>();
        let thread = Builder::new().name("secrets".to_owned());
        let started = thread.spawn(move || asked.into_iter().for_each(|work| work()));
        Self(started.is_ok().then_some(asks))
    }

    /// Without the thread, `work` is done here.
    fn add(&self, work: Work) {
        match &self.0 {
            Some(asks) => {
                if let Err(unsent) = asks.send(work) {
                    unsent.0();
                }
            }
            None => work(),
        }
    }

    fn settle(&self) {
        let (done, ended) = channel();
        self.add(Box::new(move || {
            let _ = done.send(());
        }));
        // an error is a thread that ended: nothing is on its way either
        let _ = ended.recv();
    }
}

/// Does `work`, a write to the store, after those asked for before it and without holding up who asks.
pub fn later(work: impl FnOnce() + Send + 'static) {
    QUEUE.get_or_init(Queue::start).add(Box::new(work));
}

/// Waits for every write asked for so far. Call it before the app ends, and before reading what one may be changing;
/// never from a write itself.
pub fn settle() {
    if let Some(queue) = QUEUE.get() {
        queue.settle();
    }
}

#[cfg(test)]
mod tests {
    use std::sync::{Arc, Mutex};
    use std::time::Duration;

    use super::Queue;

    #[test]
    fn a_slow_save_is_never_later_than_the_sign_out_after_it() {
        for queue in [Queue::start(), Queue(None)] {
            let stored = Arc::new(Mutex::new(None));
            let (saved, forgotten) = (stored.clone(), stored.clone());
            queue.add(Box::new(move || {
                std::thread::sleep(Duration::from_millis(50));
                saved.lock().expect("no panic").replace("session");
            }));
            queue.add(Box::new(move || {
                let had = forgotten.lock().expect("no panic").take();
                assert_eq!(had, Some("session"));
                forgotten.lock().expect("no panic").replace("signed out");
            }));
            queue.settle();
            assert_eq!(*stored.lock().expect("no panic"), Some("signed out"));
        }
    }
}
