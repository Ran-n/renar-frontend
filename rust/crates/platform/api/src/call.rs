/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:38:05.696725
+ Revised: 	2026/12/28 12:19:20.827671
*/

//! One request being put together, and its answer.

use std::fmt::Display;
use std::sync::Arc;
use std::time::Duration;

use reqwest::header::HeaderMap;
use reqwest::multipart::Form;
use reqwest::{RequestBuilder, StatusCode};
use serde::Serialize;
use serde::de::DeserializeOwned;
use serde_json::Value;

use crate::{Api, ApiError, Challenge, error};

/// The longest a file may take, either way, in place of the time every other answer gets.
pub(crate) const FILE: Duration = Duration::from_mins(30);

/// Who a request speaks for.
pub(crate) enum Bearer<'a> {
    /// The signed-in reader, or nobody when signed out.
    Session,
    /// The signed-in reader, asking for another token for the session, with `Memory::renewal` held.
    Renewal,
    /// Nobody, also when there is a session.
    Nobody,
    /// Someone half way through signing in.
    Proof(&'a str),
}

/// What a request is sent for. Its method doesn't say: a question too long for an address is a POST.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) enum Errand {
    /// It changes nothing on the server, so it can be sent again, and shared.
    Read,
    /// It may change something: it is sent once, and counted while it is under way.
    Write,
}

/// A request being put together.
#[must_use]
pub(crate) struct Call<'a> {
    api: &'a Api,
    request: RequestBuilder,
    bearer: Bearer<'a>,
    errand: Errand,
    moves_home: bool,
}

impl<'a> Call<'a> {
    pub(crate) const fn new(api: &'a Api, request: RequestBuilder) -> Self {
        Self {
            api,
            request,
            bearer: Bearer::Session,
            errand: Errand::Write,
            moves_home: false,
        }
    }

    fn map(self, change: impl FnOnce(RequestBuilder) -> RequestBuilder) -> Self {
        Self {
            request: change(self.request),
            ..self
        }
    }

    pub(crate) fn with(self, name: &str, value: impl Display) -> Self {
        self.map(|request| request.query(&[(name, value.to_string())]))
    }

    pub(crate) fn maybe(self, name: &str, value: Option<impl Display>) -> Self {
        match value {
            Some(value) => self.with(name, value),
            None => self,
        }
    }

    pub(crate) fn page(self, size: usize, from: usize) -> Self {
        self.with("limit", size)
            .maybe("offset", (from > 0).then_some(from))
    }

    pub(crate) fn json(self, body: &impl Serialize) -> Self {
        self.map(|request| request.json(body))
    }

    pub(crate) fn form(self, body: &impl Serialize) -> Self {
        self.map(|request| request.form(body))
    }

    /// A file goes along or comes back, which may take many minutes. It is asked for once.
    pub(crate) fn file(self) -> Self {
        self.map(|request| request.timeout(FILE))
    }

    /// A file to upload.
    pub(crate) fn upload(self, form: Form) -> Self {
        self.map(|request| request.multipart(form)).file()
    }

    pub(crate) fn bearer(self, bearer: Bearer<'a>) -> Self {
        Self { bearer, ..self }
    }

    /// It changes nothing on the server.
    pub(crate) fn reads(self) -> Self {
        Self {
            errand: Errand::Read,
            ..self
        }
    }

    /// The write moves what Home and the stats show.
    pub(crate) fn moves_home(self) -> Self {
        Self {
            moves_home: true,
            ..self
        }
    }

    /// Sends it by itself; the answer is a success.
    pub(crate) async fn raw(self) -> Result<Answer, ApiError> {
        let answer = self
            .api
            .exchange(self.request.build()?, (self.bearer, self.errand))
            .await?
            .checked()?;
        if self.moves_home {
            self.api.memory().home_moved();
        }
        Ok(answer)
    }

    /// Sends it; the answer is a success. A read of the session is shared with whoever asks for the same meanwhile.
    pub(crate) async fn shared(self) -> Result<Arc<Answer>, ApiError> {
        if self.errand == Errand::Read && matches!(self.bearer, Bearer::Session) {
            return self.api.read_together(self.request.build()?).await;
        }
        self.raw().await.map(Arc::new)
    }

    /// Sends it and reads what came back.
    pub(crate) async fn answer<T: DeserializeOwned>(self) -> Result<T, ApiError> {
        self.shared().await?.read()
    }

    /// Sends it; nothing comes back.
    pub(crate) async fn done(self) -> Result<(), ApiError> {
        self.raw().await.map(|_| ())
    }
}

/// `answer`, with a thing the server doesn't have as `None`.
pub(crate) fn found<T>(answer: Result<T, ApiError>) -> Result<Option<T>, ApiError> {
    match answer {
        Err(error) if error.is_missing() => Ok(None),
        other => other.map(Some),
    }
}

/// A whole answer.
pub(crate) struct Answer {
    pub(crate) status: StatusCode,
    pub(crate) path: String,
    pub(crate) headers: HeaderMap,
    pub(crate) body: Vec<u8>,
}

impl Answer {
    pub(crate) fn checked(self) -> Result<Self, ApiError> {
        if self.status.is_success() {
            return Ok(self);
        }
        let status = self.status.as_u16();
        if let Some(challenge) = self.challenge() {
            return Err(ApiError::Challenged(challenge));
        }
        tracing::info!(status, path = self.path, "the server refused a request");
        Err(ApiError::Refused {
            status,
            detail: error::detail(&self.body),
        })
    }

    fn challenge(&self) -> Option<Challenge> {
        if !matches!(self.status.as_u16(), 401 | 403) {
            return None;
        }
        let body: Value = serde_json::from_slice(&self.body).ok()?;
        let must_set_up = match body["detail"].as_str()? {
            "code_required" => false,
            "authenticator_required" => true,
            _ => return None,
        };
        let proof = body["challenge"].as_str()?.to_owned();
        Some(Challenge { must_set_up, proof })
    }

    pub(crate) fn read<T: DeserializeOwned>(&self) -> Result<T, ApiError> {
        serde_json::from_slice(&self.body).map_err(|error| {
            // where, not what: the text of the error can hold a value of the answer
            let (line, column) = (error.line(), error.column());
            tracing::error!(path = self.path, line, column, kind = ?error.classify(), "an answer can't be read");
            ApiError::Malformed
        })
    }

    pub(crate) fn header(&self, name: &str) -> Option<&str> {
        self.headers.get(name)?.to_str().ok()
    }
}
