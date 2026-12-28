/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.977719
+ Revised: 	2026/12/28 06:59:46.690830
*/

//! What the server's answers mean.

use renar_model_api::ImportStatus;
use renar_model_i18n::Lang;
use renar_platform_api::ApiError;

/// Whether an import has ended and the server only has to let go of it: it says `finished` a moment later. "Done" and
/// "Failed" are the stages its importers end on.
pub fn is_wrapping_up(status: &ImportStatus) -> bool {
    !status.finished && ["Done", "Failed"].contains(&status.stage.as_str())
}

/// What the server says when a file has too much in it, which is refused with the same number as one too large.
const TOO_MANY: [&str; 2] = [
    "This file has too many titles to import: 100,000 is the most.",
    "This file has too many comments to import: 20,000 is the most.",
];

/// What the reader is told when the server doesn't take the file. A proxy's refusals come without words of their own.
pub fn refusal(error: &ApiError, lang: Lang) -> String {
    match error {
        ApiError::Refused { detail, .. } if TOO_MANY.contains(&detail.as_str()) => error.text(lang),
        ApiError::Refused { status: 413, .. } => {
            lang.tr("That file is too large to import.").to_owned()
        }
        ApiError::Refused {
            status: 503,
            detail,
        } if detail.is_empty() => lang
            .tr("The import could not be started. Please try again shortly.")
            .to_owned(),
        error => error.text(lang),
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::ImportStatus;
    use renar_model_i18n::Lang;
    use renar_platform_api::ApiError;

    use super::{TOO_MANY, is_wrapping_up, refusal};

    /// An import the server hasn't called finished.
    fn at(stage: &str) -> ImportStatus {
        ImportStatus {
            stage: stage.into(),
            finished: false,
            error: None,
            summary: None,
            done: 0,
            total: 0,
            kind: Some("renar".into()),
        }
    }

    #[test]
    fn an_import_that_ended_waits_for_the_server_to_let_go() {
        assert!(is_wrapping_up(&at("Done")));
        assert!(is_wrapping_up(&at("Failed")));
        let finished = ImportStatus {
            finished: true,
            ..at("Done")
        };
        assert!(!is_wrapping_up(&finished));
        assert!(!is_wrapping_up(&at("Importing library")));
    }

    #[test]
    fn a_file_with_too_much_in_it_is_refused_in_the_server_s_words() {
        for detail in TOO_MANY {
            let error = ApiError::Refused {
                status: 413,
                detail: detail.into(),
            };
            assert_eq!(refusal(&error, Lang::English), detail);
            for lang in Lang::ALL.into_iter().filter(|lang| *lang != Lang::English) {
                let said = refusal(&error, lang);
                assert_eq!(said, lang.tr(detail));
                assert_ne!(said, detail, "{lang:?}");
            }
        }
    }

    #[test]
    fn a_refusal_without_words_gets_the_import_s_own() {
        let refused = |status, detail: &str| {
            let error = ApiError::Refused {
                status,
                detail: detail.into(),
            };
            refusal(&error, Lang::English)
        };
        assert_eq!(
            refused(413, "Too large"),
            "That file is too large to import."
        );
        let later = "The import could not be started. Please try again shortly.";
        assert_eq!(refused(503, ""), later);
        assert_ne!(refused(500, ""), later);
    }
}
