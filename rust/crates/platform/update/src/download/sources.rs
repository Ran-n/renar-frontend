/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:27.174879
+ Revised: 	2026/12/29 20:30:01.039651
*/

//! The two places a release's file comes from: the reader's own server (a phone), or an https address (a computer).

use std::time::Duration;

use futures_util::StreamExt;
use renar_platform_api::Api;
use reqwest::header::RANGE;
use reqwest::{Client, Response, StatusCode};

use super::{Body, Broken, OpenError, Sent, Source, Stop};
use crate::release::{may_be_fetched, scheme_of};

/// A request for a release's file may take as long as the download's own deadline.
const WHOLE: Duration = Duration::from_mins(30);

/// A file the reader's server names: asked through the app's one client, so it goes where every other request goes.
pub struct ServerFile {
    /// The server.
    pub api: Api,
    /// The file's address as the server gave it: a path of its own, or an https address.
    pub address: String,
}

/// A file at an https address, asked with a client of the updater's own.
pub struct WebFile {
    /// The client.
    pub client: Client,
    /// The address.
    pub address: String,
}

fn not_https() -> OpenError {
    OpenError::Stop(Stop::NotHttps)
}

/// A request that failed before an answer: a refused plain-http hop stops the download, anything else is the
/// connection, which is tried again. The address stays out of the words: it may carry a token.
fn unsent(error: &reqwest::Error) -> OpenError {
    if error.is_builder() || error.is_redirect() {
        return not_https();
    }
    let what = if error.is_timeout() {
        "the request timed out"
    } else {
        "the connection failed"
    };
    OpenError::Broken(Broken(what.into()))
}

/// The file in an answer to a request for its bytes from `from` on: only a 200 or a 206 carries it. A 416 says there
/// are none, as when the last byte came just before the app closed.
fn body_of(answer: Response, from: u64) -> Result<Body, OpenError> {
    let status = answer.status();
    if status == StatusCode::RANGE_NOT_SATISFIABLE && from > 0 {
        return Ok(Body {
            sent: Sent::Nothing,
            length: Some(0),
            chunks: futures_util::stream::empty().boxed(),
        });
    }
    if !status.is_success() {
        let refused = format!("the server answered {}", status.as_u16());
        return Err(OpenError::Stop(Stop::Failed(refused)));
    }
    let length = answer.content_length();
    let chunks = answer.bytes_stream().map(|chunk| match chunk {
        Ok(bytes) => Ok(bytes.to_vec()),
        Err(error) if error.is_timeout() => Err(Broken("the request timed out".into())),
        Err(_) => Err(Broken("the connection failed".into())),
    });
    // a browser's stream isn't `Send`, and its page has one thread
    #[cfg(target_family = "wasm")]
    let chunks = send_wrapper::SendWrapper::new(chunks);
    let sent = if status == StatusCode::PARTIAL_CONTENT {
        Sent::Rest
    } else {
        Sent::Whole
    };
    Ok(Body {
        sent,
        length,
        chunks: chunks.boxed(),
    })
}

impl Source for ServerFile {
    async fn open(&self, from: u64) -> Result<Body, OpenError> {
        if !may_be_fetched(&self.address) {
            return Err(not_https());
        }
        let address = self.api.file_address(&self.address);
        if scheme_of(&address).as_deref() != Some("https") {
            return Err(not_https());
        }
        let answer = self.api.release_file(&address, from).await;
        body_of(answer.map_err(|error| unsent(&error))?, from)
    }
}

impl Source for WebFile {
    async fn open(&self, from: u64) -> Result<Body, OpenError> {
        if scheme_of(&self.address).as_deref() != Some("https") {
            return Err(not_https());
        }
        let mut request = self.client.get(&self.address).timeout(WHOLE);
        request = request.header("Accept", "application/octet-stream");
        if from > 0 {
            request = request.header(RANGE, format!("bytes={from}-"));
        }
        let answer = request.send().await;
        body_of(answer.map_err(|error| unsent(&error))?, from)
    }
}
