/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.015386
+ Revised: 	2026/12/29 20:30:02.032387
*/

//! Where an import is: picking the file, sending it, and the server's work on it. All of it goes on when the screen is
//! closed.

mod reader;

use std::time::Duration;

use dioxus::prelude::*;
use futures_util::future::join;
use renar_model_api::{ImportSource, ImportStatus};
use renar_platform_api::{Api, ApiError};
use renar_platform_files::File;
use renar_ui_auth::ended;
use renar_ui_profile::{pick_file, refresh};
use renar_ui_shared::{Change, Changes, Words, outlive};

use super::answers::{is_wrapping_up, refusal};
use super::state::{Line, Offered, Phase};
use crate::parts::failure;
use crate::patience::Patience;
use reader::{Untold, reader};

pub use reader::use_job;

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
    /// Whose it is.
    reader: Signal<Option<i64>>,
    words: Words,
}

/// Runs `work` to its end, also when the screen closes.
fn run(work: impl Future<Output = ()> + 'static) {
    drop(outlive(work));
}

impl Job {
    /// Whether the one who asked, `mine`, is still signed in. If not, their import is no longer followed: the next time
    /// its screen opens it asks the server.
    fn is_still_of(mut self, mine: Option<i64>) -> bool {
        let is_theirs = *self.reader.peek() == mine;
        let is_here = reader() == mine;
        if is_theirs && !is_here {
            self.reader.set(None);
            self.forget();
        }
        is_theirs && is_here
    }

    /// Asks the server for the sources and for an import under way.
    pub fn load(mut self) {
        self.offered.set(Offered::Waiting);
        let mine = reader();
        run(async move {
            let api = consume_context::<Api>();
            let (sources, status) = join(api.import_sources(), api.import_status()).await;
            if !self.is_still_of(mine) {
                return;
            }
            match sources.and_then(|sources| status.map(|status| (sources, status))) {
                Ok((sources, status)) => self.offer(sources, status).await,
                Err(error) if ended(&error) => {}
                Err(error) => self.offered.set(Offered::Failed(self.words.error(&error))),
            }
        });
    }

    /// Shows the `sources`, and follows the import of `status` when one is under way and nothing follows it yet. One that
    /// ended while the app was closed is told now.
    async fn offer(mut self, sources: Vec<ImportSource>, status: ImportStatus) {
        self.offered.set(Offered::Ready(sources));
        if *self.phase.peek() != Phase::Picking {
            return;
        }
        let untold = Untold::of(reader());
        match (&status.kind, status.finished) {
            (Some(_), false) => self.follow(status).await,
            (Some(_), true) if untold.is_there() => self.finish(status).await,
            _ => untold.forget(), // the server has forgotten it too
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
        run(async move {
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
        let (source, mine) = (self.chosen.peek().clone(), reader());
        match api.import(file.name, file.bytes, source).await {
            Ok(()) => {
                Untold::of(mine).note();
                self.watch(mine).await;
            }
            Err(_) if !self.is_still_of(mine) => {}
            Err(error) => self.stop(&error, &refusal(&error, self.words.lang())),
        }
    }

    /// Returns to picking, and says why.
    fn stop(mut self, error: &ApiError, why: &str) {
        if ended(error) {
            self.line.set(Line::Nothing);
            self.phase.set(Phase::Picking);
        } else {
            self.give_up(why.to_owned());
        }
    }

    fn give_up(mut self, why: String) {
        Self::tell(&why);
        self.line.set(Line::Wrong(why));
        self.phase.set(Phase::Picking);
    }

    /// Shows `status`, of an import already under way, and what comes after it.
    async fn follow(mut self, status: ImportStatus) {
        self.phase.set(Phase::Running(status));
        let mine = reader();
        renar_platform_time::sleep(EVERY).await;
        self.watch(mine).await;
    }

    async fn watch(mut self, mine: Option<i64>) {
        let api = consume_context::<Api>();
        let mut patience = Patience::default();
        loop {
            let status = api.import_status().await;
            if !self.is_still_of(mine) {
                return;
            }
            match status {
                Ok(status) if status.finished => {
                    self.line.set(Line::Nothing);
                    return self.finish(status).await;
                }
                Ok(status) => {
                    patience = Patience::default();
                    self.show(status);
                    renar_platform_time::sleep(EVERY).await;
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
        Untold::of(reader()).forget();
        if status.error.is_some() {
            let why = status.error.as_deref();
            let line = failure("Import failed: {error}", why, self.words.lang());
            return self.give_up(line);
        }
        self.phase.set(Phase::Complete {
            kind: status.kind.unwrap_or_default(),
            summary: status.summary.unwrap_or_default(),
        });
        Self::tell(self.words.tr("Import complete"));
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
