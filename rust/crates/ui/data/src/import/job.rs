/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.015386
+ Revised: 	2026/12/25 10:20:09.409196
*/

//! Where an import is: picking the file, sending it, and the server's work on it.

use std::time::Duration;

use dioxus::core::{ScopeId, current_scope_id};
use dioxus::prelude::*;
use futures_util::future::join;
use renar_model_api::{ImportSource, ImportStatus};
use renar_platform_api::{Api, ApiError};
use renar_platform_files::File;
use renar_ui_auth::ended;
use renar_ui_profile::{pick_file, refresh};
use renar_ui_shared::{Change, Changes, Words, spawn_in, use_words};

use super::answers::{is_wrapping_up, refusal};
use super::state::{Line, Offered, Phase};
use crate::parts::failure;
use crate::patience::Patience;

/// How often the server is asked while it works.
const EVERY: Duration = Duration::from_secs(1);
/// `.7z` and `.zip` files. Many phones don't know a `.7z` file's type and call it plain bytes.
const KINDS: [&str; 4] = [
    "application/x-7z-compressed",
    "application/zip",
    "application/x-zip-compressed",
    "application/octet-stream",
];

/// The import.
#[derive(Clone, Copy, PartialEq)]
pub struct Job {
    /// The apps to choose from.
    pub offered: Signal<Offered>,
    /// The kind of the one chosen.
    pub chosen: Signal<Option<String>>,
    /// Where it is.
    pub phase: Signal<Phase>,
    /// The line under the button.
    pub line: Signal<Line>,
    words: Words,
    /// The screen: its parts come and go while the import is followed.
    scope: ScopeId,
}

/// Learns what can be imported, and follows an import that is already under way.
pub fn use_job() -> Job {
    let job = Job {
        offered: use_signal(|| Offered::Waiting),
        chosen: use_signal(|| None),
        phase: use_signal(|| Phase::Picking),
        line: use_signal(|| Line::Nothing),
        words: use_words(),
        scope: use_hook(current_scope_id),
    };
    use_hook(|| job.load());
    job
}

impl Job {
    /// Runs `work` for as long as the screen is there.
    fn run(self, work: impl Future<Output = ()> + 'static) {
        spawn_in(self.scope, work);
    }

    /// Asks the server for the sources and for an import under way.
    pub fn load(mut self) {
        self.offered.set(Offered::Waiting);
        self.run(async move {
            let api = consume_context::<Api>();
            let (sources, status) = join(api.import_sources(), api.import_status()).await;
            match sources.and_then(|sources| status.map(|status| (sources, status))) {
                Ok((sources, status)) => self.offer(sources, status).await,
                Err(error) if ended(&error) => {}
                Err(error) => self.offered.set(Offered::Failed(self.words.error(&error))),
            }
        });
    }

    /// Shows the `sources`, and follows the import of `status` when one is under way.
    async fn offer(mut self, sources: Vec<ImportSource>, status: ImportStatus) {
        self.offered.set(Offered::Ready(sources));
        if status.kind.is_some() && !status.finished {
            self.follow(status).await;
        }
    }

    /// The file comes from the app of this `kind`.
    pub fn choose(mut self, kind: String) {
        self.chosen.set(Some(kind));
    }

    /// Whether a file can be picked now.
    pub fn can_pick(self) -> bool {
        self.chosen.read().is_some() && *self.phase.read() == Phase::Picking
    }

    /// Lets the reader pick the file, and sends it.
    pub fn pick(mut self) {
        self.run(async move {
            match pick_file(&KINDS, self.words).await {
                Ok(Some(file)) => self.send(file).await,
                Ok(None) => {}
                Err(why) => self.line.set(Line::Wrong(why)),
            }
        });
    }

    async fn send(mut self, file: File) {
        if *self.phase.peek() != Phase::Picking {
            return;
        }
        self.phase.set(Phase::Sending);
        self.line.set(Line::News(self.words.tr("Uploading…")));
        let api = consume_context::<Api>();
        let source = self.chosen.peek().clone();
        match api.import(file.name, file.bytes, source).await {
            Ok(()) => self.watch().await,
            Err(error) => self.stop(&error, &refusal(&error, self.words.lang())),
        }
    }

    /// Returns to picking, and says why.
    fn stop(mut self, error: &ApiError, why: &str) {
        if !ended(error) {
            self.give_up(why.to_owned());
        }
    }

    fn give_up(&mut self, why: String) {
        self.line.set(Line::Wrong(why));
        self.phase.set(Phase::Picking);
    }

    /// Shows `status`, of an import already under way, and what comes after it.
    async fn follow(mut self, status: ImportStatus) {
        self.phase.set(Phase::Running(status));
        tokio::time::sleep(EVERY).await;
        self.watch().await;
    }

    async fn watch(mut self) {
        let api = consume_context::<Api>();
        let mut patience = Patience::default();
        loop {
            match api.import_status().await {
                Ok(status) if status.finished => {
                    self.line.set(Line::Nothing);
                    return self.finish(status).await;
                }
                Ok(status) => {
                    patience = Patience::default();
                    self.show(status);
                    tokio::time::sleep(EVERY).await;
                }
                Err(error) if patience.allows(&error) => {
                    self.line
                        .set(Line::News(self.words.tr("Connection lost, retrying…")));
                    patience.rest().await;
                }
                Err(error) => return self.stop(&error, &self.words.error(&error)),
            }
        }
    }

    /// Shows `status`, of an import the server is still working on. Its last one stays while the server lets go.
    fn show(mut self, status: ImportStatus) {
        self.line.set(Line::Nothing);
        if !is_wrapping_up(&status) {
            self.phase.set(Phase::Running(status));
        }
    }

    async fn finish(mut self, status: ImportStatus) {
        if status.error.is_some() {
            let why = status.error.as_deref();
            let line = failure("Import failed: {error}", why, self.words.lang());
            return self.give_up(line);
        }
        self.phase.set(Phase::Complete {
            kind: status.kind.unwrap_or_default(),
            summary: status.summary.unwrap_or_default(),
        });
        consume_context::<Changes>().note(Change::Everything);
        // a copy of Renar's own also brings the profile's settings
        if let Err(error) = refresh().await
            && !ended(&error)
        {
            tracing::warn!(%error, "the account couldn't be read again after an import");
        }
    }
}

#[cfg(test)]
mod tests;
