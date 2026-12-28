/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.857916
+ Revised: 	2026/12/28 05:51:18.431613
*/

//! Where the copy is, and what can be done about it.

use std::time::Duration;

use dioxus::prelude::*;
use renar_model_api::ExportStatus;
use renar_platform_api::{Api, ApiError};
use renar_platform_files::File;
use renar_ui_auth::ended;
use renar_ui_profile::save_file;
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
            Err(error) => self.lose_sight(&error),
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

    /// The server doesn't say how far the copy is: asking for another could be refused while one waits to be downloaded.
    fn lose_sight(mut self, error: &ApiError) {
        self.action.set(Action::Look);
        self.renewable.set(false);
        self.fail(error);
    }

    /// Asks the server again how far the copy is.
    pub fn look(mut self) {
        self.shown.set(Shown::Loading);
        spawn(self.open());
    }

    /// Whether the main button can do something: not before the server has said how far the copy is.
    pub fn can_act(self) -> bool {
        !(self.busy)() && !(self.downloading)() && *self.shown.read() != Shown::Loading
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
                Ok(status) if self.show(&status) => {
                    patience = Patience::default();
                    tokio::time::sleep(EVERY).await;
                }
                Ok(_) => return,
                Err(error) if patience.allows(&error) => {
                    let line = self.words.tr("Connection lost, retrying…").to_owned();
                    self.shown.set(Shown::At(Stage::Processing, line));
                    patience.rest().await;
                }
                Err(error) => return self.lose_sight(&error),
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

    /// Downloads the copy and lets the reader choose where to save it.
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
        save_file(file, KIND, self.words).await.err()
    }
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_ui_shared::testing::{settle, use_app};

    use super::super::state::Action;
    use super::{Job, use_job};

    #[test]
    fn a_copy_the_server_cannot_tell_about_is_asked_about_again() {
        fn app() -> Element {
            use_app();
            let job = use_job();
            use_context_provider(|| job);
            rsx! {}
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        let job = dom.in_scope(ScopeId::APP, consume_context::<Job>);
        let state =
            |dom: &VirtualDom| dom.in_scope(ScopeId::APP, || (job.can_act(), *job.action.peek()));
        assert!(!state(&dom).0, "nothing can be asked for before the answer");
        settle(&mut dom);
        assert_eq!(state(&dom), (true, Action::Look));
        dom.in_scope(ScopeId::APP, || job.look());
        assert!(!state(&dom).0);
    }
}
