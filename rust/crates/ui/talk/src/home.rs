/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.089869
+ Revised: 	2026/12/28 12:03:42.496804
*/

//! Work that belongs to a whole section and not to the button that started it.

use std::collections::BTreeSet;

use dioxus::core::{ScopeId, Task, current_scope_id};
use dioxus::prelude::*;
use renar_model_api::{Entry, EntryChange};
use renar_platform_api::{Api, ApiError};
use renar_ui_shared::{outlive, spawn_in, write_entry};
use renar_ui_watch::complain;

use crate::failure::complain_of_post;

/// Something the reader sends, which goes once at a time: two different ones don't wait for each other.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub enum Job {
    /// A new comment, or a reply to this one.
    Post(Option<i64>),
    /// Deleting the comment, or the review, with this id.
    Delete(i64),
    /// Liking or disliking the comment, or the review, with this id: the two pills wait for each other.
    React(i64),
    /// The reader's review, new or changed.
    Review,
    /// What a button of a book's page sends: they all wait for one another.
    Book,
}

impl Job {
    /// Tells the reader why it failed.
    fn complain(self, error: &ApiError) {
        match self {
            Self::React(_) => complain_of_post(error),
            Self::Post(_) | Self::Delete(_) | Self::Review | Self::Book => complain(error, None),
        }
    }
}

/// The section work runs in. A row's own tasks end when the row is drawn again without it; the section's don't.
#[derive(Clone, Copy, PartialEq)]
pub struct Home {
    scope: ScopeId,
    /// What is on its way.
    busy: Signal<BTreeSet<Job>>,
}

/// The component that calls it is the section.
#[must_use]
pub fn use_home() -> Home {
    let busy = use_signal(BTreeSet::new);
    use_hook(|| Home {
        scope: current_scope_id(),
        busy,
    })
}

impl Home {
    /// Starts `work`, which ends with the section.
    pub fn run(self, work: impl Future<Output = ()> + 'static) -> Task {
        spawn_in(self.scope, work)
    }

    /// Sends `job` once at a time: a second press while the same is on its way does nothing, so the button that sends it
    /// is off meanwhile ([`Self::is_busy`]). A failure is told, and only a success goes on to `then`.
    pub fn once<T, F>(
        mut self,
        job: Job,
        send: impl FnOnce(Api) -> F,
        then: impl FnOnce(T) + 'static,
    ) where
        T: 'static,
        F: Future<Output = Result<T, ApiError>> + 'static,
    {
        if !self.busy.write().insert(job) {
            return;
        }
        let sending = send(consume_context::<Api>());
        self.run(async move {
            let answer = outlive(sending).await;
            self.busy.write().remove(&job);
            match answer {
                Some(Ok(answer)) => then(answer),
                Some(Err(error)) => job.complain(&error),
                None => {}
            }
        });
    }

    /// Whether `job` is on its way; the caller is redrawn when anything starts or ends.
    #[must_use]
    pub fn is_busy(self, job: Job) -> bool {
        self.busy.read().contains(&job)
    }
}

/// Changes the library entry `entry`, after what was asked of it before, and tells every screen how it is now, whether or
/// not the one that asked is still there.
///
/// # Errors
/// What the server or the way to it failed with.
pub async fn save_entry(entry: i64, change: EntryChange) -> Result<Entry, ApiError> {
    let api = consume_context::<Api>();
    let saving = async move { api.change_entry(entry, &change).await };
    write_entry(entry, saving, |saved| Some(saved)).await
}

#[cfg(test)]
mod tests {
    use std::cell::RefCell;
    use std::rc::Rc;

    use dioxus::prelude::*;
    use renar_ui_shared::testing::{settle, use_app};

    use super::{Home, Job, use_home};

    /// Deleting a comment while another was being sent did nothing, and said nothing.
    #[test]
    fn only_the_same_thing_is_not_sent_twice() {
        fn app() -> Element {
            use_app();
            let home = use_home();
            use_context_provider(|| home);
            rsx! {}
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        let heard = Rc::new(RefCell::new(Vec::new()));
        let jobs = [
            Job::Post(None),
            Job::Post(None),
            Job::Delete(7),
            Job::Post(Some(7)),
            Job::Delete(7),
        ];
        let press = |home: Home, job| {
            let heard = heard.clone();
            let send = move |_| async move {
                heard.borrow_mut().push(job);
                std::future::pending().await
            };
            home.once(job, send, |()| {});
        };
        dom.in_scope(ScopeId::APP, || {
            let home = consume_context::<Home>();
            for job in jobs {
                press(home, job);
            }
        });
        settle(&mut dom);
        let once = [Job::Post(None), Job::Delete(7), Job::Post(Some(7))];
        assert_eq!(*heard.borrow(), once);
        dom.in_scope(ScopeId::APP, || {
            let home = consume_context::<Home>();
            assert!(home.is_busy(Job::Delete(7)) && !home.is_busy(Job::Delete(8)));
        });
    }
}
