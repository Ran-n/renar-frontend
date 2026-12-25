/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:13.041378
+ Revised: 	2026/12/25 01:41:26.480777
*/

//! What can go wrong with a request, and the words a reader is shown for it.

use renar_model_i18n::{Lang, fill, server_text};
use serde_json::Value;

use crate::Challenge;

/// A request that failed. `Display` is for the log; [`ApiError::text`] is for the reader.
#[derive(Debug, Clone, PartialEq, Eq, thiserror::Error)]
pub enum ApiError {
    /// The server couldn't be reached.
    #[error("the server can't be reached")]
    Unreachable,
    /// The password was right, and signing in needs the authenticator next.
    #[error("signing in needs the authenticator")]
    Challenged(Challenge),
    /// The server refused or failed.
    #[error("the server answered HTTP {status}")]
    Refused {
        /// The HTTP status.
        status: u16,
        /// The server's own words, in English; empty when it had none. They can repeat what the reader typed, so they
        /// stay out of the log.
        detail: String,
    },
    /// The answer belongs to a session that has ended: nothing of it may be shown in the next one.
    #[error("the session this request belonged to has ended")]
    SessionOver,
    /// The answer can't be read, or the request couldn't be made: a bug, here or in the server.
    #[error("the request or its answer was malformed")]
    Malformed,
}

impl ApiError {
    /// The server no longer accepts the session (or never accepted the password).
    #[must_use]
    pub const fn is_signed_out(&self) -> bool {
        matches!(self, Self::Refused { status: 401, .. })
    }

    /// The server has no such thing, or no longer.
    #[must_use]
    pub const fn is_missing(&self) -> bool {
        matches!(self, Self::Refused { status: 404, .. })
    }

    /// What the reader is shown. Server words the app can't translate become a general line, so English never reaches a
    /// screen in another language.
    #[must_use]
    pub fn text(&self, lang: Lang) -> String {
        let line = match self {
            Self::Unreachable => "Cannot reach server",
            Self::SessionOver => "Your session has ended. Please try again.",
            Self::Malformed | Self::Challenged(_) => "Something went wrong",
            Self::Refused { status, detail } => return refused(*status, detail, lang),
        };
        lang.tr(line).to_owned()
    }
}

fn refused(status: u16, detail: &str, lang: Lang) -> String {
    server_text(detail, lang).unwrap_or_else(|| {
        if !detail.is_empty() {
            tracing::warn!(status, "the server's words have none in the app");
        }
        let line = "The server returned an error (HTTP {status}). Please try again.";
        fill(lang.tr(line), &[("status", &status.to_string())])
    })
}

impl From<reqwest::Error> for ApiError {
    fn from(error: reqwest::Error) -> Self {
        // the address can carry what the reader searched for, so it stays out of the log
        let error = error.without_url();
        if error.is_builder() || error.is_redirect() {
            tracing::error!(%error, "a request couldn't be made");
            Self::Malformed
        } else {
            tracing::warn!(%error, "the server can't be reached");
            Self::Unreachable
        }
    }
}

/// The server's `detail` in an error answer, or nothing when it has none: a proxy's page never reaches a screen.
pub(crate) fn detail(body: &[u8]) -> String {
    let body: Value = serde_json::from_slice(body).unwrap_or_default();
    match &body["detail"] {
        Value::String(detail) => detail.clone(),
        Value::Array(problems) => problems.first().map(problem).unwrap_or_default(),
        _ => String::new(),
    }
}

/// A refused form's first problem as `<field>: <message>`, which `server_text` reads.
fn problem(first: &Value) -> String {
    let message = first["msg"].as_str().unwrap_or_default();
    let message = message.strip_prefix("Value error, ").unwrap_or(message);
    let place = first["loc"].as_array().map_or(&[][..], Vec::as_slice);
    let field = place
        .iter()
        .filter_map(Value::as_str)
        .rfind(|part| *part != "body");
    field.map_or_else(|| message.to_owned(), |field| format!("{field}: {message}"))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_the_server_s_own_words_are_read_from_an_error() {
        assert_eq!(detail(br#"{"detail": "Incorrect code"}"#), "Incorrect code");
        assert_eq!(detail(b"<html>502</html>"), "");
        assert_eq!(detail(b""), "");
        assert_eq!(detail(br#"["detail"]"#), "");
        let form = br#"{"detail": [{"loc": ["body", "username"], "msg": "Value error, Too short"}, {"msg": "other"}]}"#;
        assert_eq!(detail(form), "username: Too short");
        assert_eq!(
            detail(br#"{"detail": [{"msg": "Wrong", "loc": [0]}]}"#),
            "Wrong"
        );
    }

    #[test]
    fn a_reader_sees_known_words_or_a_general_line_in_their_language() {
        let refused = |status, detail: &str| ApiError::Refused {
            status,
            detail: detail.into(),
        };
        assert_eq!(
            refused(400, "Incorrect code").text(Lang::English),
            "Incorrect code"
        );
        let general = refused(503, "never heard of this").text(Lang::Galician);
        assert!(general.contains("503"), "{general}");
        assert!(!general.contains("never heard"), "{general}");
        assert_ne!(
            ApiError::Unreachable.text(Lang::Galician),
            "Cannot reach server"
        );
        assert!(refused(401, "").is_signed_out());
        assert!(refused(404, "").is_missing());
    }
}
