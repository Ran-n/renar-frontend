/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.857916
+ Revised: 	2026/12/25 02:50:27.857916
*/

//! Where the copy is, and what can be done about it.

use std::time::Duration;

use dioxus::prelude::*;
use renar_model_api::ExportStatus;
use renar_platform_api::{Api, ApiError};
use renar_platform_files::{File, share};
use renar_ui_auth::ended;
use renar_ui_profile::aside;
use renar_ui_shared::{Toasts, Words, use_words};

use super::state::{Action, Shown, Stage, read};
use crate::patience::Patience;

/// How often the server is asked while it works.
const EVERY: Duration = Duration::from_secs(2);
/// The kind of file the copy is.
const KIND: &str = "application/x-7z-compressed";

/// The copy.
#[derive(Clone, Copy, PartialEq)]
pub struct Job {
    /// The line under the buttons.
    pub shown: Signal<Shown>,
    /// The main button.
    pub action: Signal<Action>,
    /// A copy is ready and another can be asked for.
    pub renewable: Signal<bool>,
    /// One is being asked for or made.
    pub busy: Signal<bool>,
    /// It is being downloaded.
    pub downloading: Signal<bool>,
    words: Words,
}

/// Asks the server how far the last copy is, and follows it while it is being made.
pub fn use_job() -> Job {
    let job = Job {
        shown: use_signal(|| Shown::Loading),
        action: use_signal(|| Action::Request),
        renewable: use_signal(|| false),
        busy: use_signal(|| false),
        downloading: use_signal(|| false),
        words: use_words(),
    };
    use_future(move || job.open());
    job
}

impl Job {
    async fn open(self) {
        let api = consume_context::<Api>();
        match api.export_status().await {
            Ok(status) if self.show(&status) => {
                tokio::time::sleep(EVERY).await;
                self.follow().await;
            }
            Ok(_) => {}
            Err(error) => self.fail(&error),
        }
    }

    /// Shows `status`; `true` while there is more to come.
    fn show(mut self, status: &ExportStatus) -> bool {
        let (shown, action) = read(status, self.words.lang());
        self.shown.set(shown);
        self.busy.set(action.is_none());
        if let Some(action) = action {
            self.action.set(action);
        }
        self.renewable.set(action == Some(Action::Download));
        action.is_none()
    }

    fn fail(mut self, error: &ApiError) {
        if !ended(error) {
            self.shown
                .set(Shown::At(Stage::Failed, self.words.error(error)));
            self.busy.set(false);
        }
    }

    async fn follow(mut self) {
        let api = consume_context::<Api>();
        let mut patience = Patience::default();
        loop {
            match api.export_status().await {
                Ok(status) => {
                    patience = Patience::default();
                    if !self.show(&status) {
                        return;
                    }
                    tokio::time::sleep(EVERY).await;
                }
                Err(error) if patience.allows(&error) => {
                    let line = self.words.tr("Connection lost, retrying…").to_owned();
                    self.shown.set(Shown::At(Stage::Processing, line));
                    patience.rest().await;
                }
                Err(error) => return self.fail(&error),
            }
        }
    }

    /// Asks for a new copy. When the server refuses, the one before is still there to download.
    pub fn request(mut self) {
        if *self.busy.peek() {
            return;
        }
        self.busy.set(true);
        let line = self.words.tr("Requesting…").to_owned();
        self.shown.set(Shown::At(Stage::Queued, line));
        spawn(async move {
            match consume_context::<Api>().request_export().await {
                Ok(()) => self.follow().await,
                Err(error) => self.fail(&error),
            }
        });
    }

    /// Downloads the copy and hands it to the system's share sheet, which also saves it.
    pub fn download(mut self) {
        if *self.downloading.peek() {
            return;
        }
        self.downloading.set(true);
        spawn(async move {
            let problem = self.fetch().await;
            self.downloading.set(false);
            if let Some(problem) = problem {
                consume_context::<Toasts>().complain(problem);
            }
        });
    }

    /// What to tell the reader, if anything.
    async fn fetch(self) -> Option<String> {
        let copy = match consume_context::<Api>().download_export().await {
            Ok(copy) => copy,
            Err(error) if ended(&error) => return None,
            Err(error) => return Some(self.words.error(&error)),
        };
        let file = File {
            name: copy.name,
            bytes: copy.bytes,
        };
        let done = aside(move || share(&file, KIND)).await;
        if matches!(done, Some(Ok(()))) {
            return None;
        }
        tracing::warn!(?done, "the copy couldn't be handed on");
        Some(self.words.tr("Could not save the file").to_owned())
    }
}
