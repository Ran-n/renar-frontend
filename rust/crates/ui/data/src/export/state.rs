/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.897382
+ Revised: 	2026/12/28 05:51:18.532756
*/

//! How far the copy is, and what the screen makes of it.

use renar_model_api::ExportStatus;
use renar_model_i18n::Lang;

use crate::parts::failure;

/// How far it is, as its line is drawn.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Stage {
    /// It waits for its turn.
    Queued,
    /// It is being made.
    Processing,
    /// It can be downloaded.
    Ready,
    /// Something went wrong.
    Failed,
}

/// What is under the buttons.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Shown {
    /// The server hasn't said anything yet.
    Loading,
    /// No copy was ever asked for.
    Nothing,
    /// How far it is, in words.
    At(Stage, String),
}

/// What the main button does.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Action {
    /// Asks for the copy.
    Request,
    /// Asks for it again, after it failed.
    Retry,
    /// Asks how far it is: the server couldn't be reached.
    Look,
    /// Downloads it.
    Download,
}

/// What `status` means: the line, and what the button does from now on, `None` while the server works.
pub fn read(status: &ExportStatus, lang: Lang) -> (Shown, Option<Action>) {
    let at = |stage, line: &'static str| Shown::At(stage, lang.tr(line).to_owned());
    match status.state.as_str() {
        "queued" => (at(Stage::Queued, "Queued…"), None),
        "processing" => (at(Stage::Processing, "Preparing your export…"), None),
        "ready" => (
            at(Stage::Ready, "Your export is ready."),
            Some(Action::Download),
        ),
        "failed" => {
            let line = failure("Export failed: {error}", status.error.as_deref(), lang);
            (Shown::At(Stage::Failed, line), Some(Action::Retry))
        }
        _ => (Shown::Nothing, Some(Action::Request)),
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::ExportStatus;
    use renar_model_i18n::Lang;

    use super::{Action, Shown, Stage, read};

    #[test]
    fn the_button_follows_how_far_the_copy_is() {
        let read = |state: &str| {
            let status = ExportStatus {
                state: state.into(),
                error: None,
            };
            let (shown, action) = read(&status, Lang::English);
            let stage = match shown {
                Shown::At(stage, _) => Some(stage),
                _ => None,
            };
            (stage, action)
        };
        assert_eq!(read("queued"), (Some(Stage::Queued), None));
        assert_eq!(read("processing"), (Some(Stage::Processing), None));
        assert_eq!(read("ready"), (Some(Stage::Ready), Some(Action::Download)));
        assert_eq!(read("failed"), (Some(Stage::Failed), Some(Action::Retry)));
        assert_eq!(read("never_requested"), (None, Some(Action::Request)));
    }
}
