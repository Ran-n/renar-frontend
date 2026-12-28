/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 05:51:10.387307
+ Revised: 	2026/12/28 05:51:10.387307
*/

//! Whose import it is, and whether they know how it ended: it goes on when its screen is closed, and even when the app
//! is, and is told once.

use dioxus::core::{provide_root_context, try_consume_context};
use dioxus::prelude::*;
use renar_platform_settings::Settings;
use renar_ui_shared::{Account, Nav, Screen, Toasts, Words, use_words};

use super::super::state::{Line, Offered, Phase};
use super::Job;

/// Who is signed in.
pub(super) fn reader() -> Option<i64> {
    consume_context::<Account>().now().map(|user| user.id)
}

fn job() -> Job {
    try_consume_context().unwrap_or_else(|| {
        provide_root_context(Job {
            offered: Signal::new_in_scope(Offered::Waiting, ScopeId::ROOT),
            chosen: Signal::new_in_scope(None, ScopeId::ROOT),
            phase: Signal::new_in_scope(Phase::Picking, ScopeId::ROOT),
            line: Signal::new_in_scope(Line::Nothing, ScopeId::ROOT),
            reader: Signal::new_in_scope(None, ScopeId::ROOT),
            words: consume_context::<Words>(),
        })
    })
}

/// The import of whoever is signed in, which its screen shows from the start or takes up again.
pub fn use_job() -> Job {
    let _ = use_words(); // redrawn in another language
    let job = use_hook(|| {
        let mut job = job();
        if *job.reader.peek() != reader() {
            job.reader.set(reader());
            job.forget();
        }
        job.load();
        job
    });
    use_drop(move || job.close());
    job
}

impl Job {
    pub(super) fn forget(mut self) {
        self.chosen.set(None);
        self.phase.set(Phase::Picking);
        self.line.set(Line::Nothing);
    }

    /// The screen closes: how an import ended has been read, and one under way goes on.
    fn close(self) {
        let ended = matches!(*self.phase.peek(), Phase::Complete { .. } | Phase::Picking);
        if ended {
            self.forget();
        }
    }

    /// Tells how it ended to a reader who is on another screen. The import's own says it when they return.
    pub(super) fn tell(line: &str) {
        if !consume_context::<Nav>().is_open(&Screen::Import) {
            consume_context::<Toasts>().say(line);
        }
    }
}

/// What this device remembers of an import the server took: the reader hasn't been told how it ended.
#[derive(Clone)]
pub(super) struct Untold {
    settings: Settings,
    key: String,
}

impl Untold {
    /// Of `reader`'s last import.
    pub fn of(reader: Option<i64>) -> Self {
        let reader = reader.map_or_else(String::new, |reader| reader.to_string());
        Self {
            settings: consume_context(),
            key: format!("renar.import_untold.{reader}"),
        }
    }

    pub fn is_there(&self) -> bool {
        self.settings.get(&self.key).unwrap_or(false)
    }

    pub fn note(&self) {
        self.settings.set(&self.key, &true);
    }

    pub fn forget(&self) {
        if self.is_there() {
            self.settings.remove(&self.key);
        }
    }
}
