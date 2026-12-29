/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:27.483091
+ Revised: 	2026/12/29 21:51:38.256877
*/

//! A computer's feed: GitHub and GitLab, both asked at once, the newer answer taken, and the release proven (its
//! `.b3` hash and its `.minisig` statement) before any of its file is asked for. The reader's server is not asked.

use std::time::Duration;

use futures_util::StreamExt;
use futures_util::future::join;
use reqwest::Client;
use serde_json::Value;

use super::forge_json::{ForgeRelease, parse_github, parse_gitlab};
use super::{Checked, Notice};
use crate::release::Offer;
use crate::signature::PublicKey;
use crate::signature::hashes::parse_b3;
use crate::signature::minisign::{Statement, check_statement};
use crate::target::{VERSION, setup_name};
use crate::version::{is_newer, parts};

/// What the releases asked about came to, and whether something of them couldn't be read.
struct Found {
    checked: Checked,
    unread: bool,
}

/// GitHub's newest release of the project.
pub const GITHUB: &str = "https://api.github.com/repos/Ran-n/renar-frontend/releases/latest";
/// GitLab's newest release of the project.
pub const GITLAB: &str =
    "https://gitlab.com/api/v4/projects/Ran-n%2Frenar-frontend/releases/permalink/latest";

#[cfg(not(target_family = "wasm"))]
const CONNECT: Duration = Duration::from_secs(10);
/// The whole answer: a body trickling in still ends here.
const ANSWER: Duration = Duration::from_mins(2);
/// The largest answer read: a release listing or a `.b3` or `.minisig` file, never a program.
const MAX_ANSWER_BYTES: usize = 256 << 10;

/// The client for forge answers and small files: https only, redirects included, and nothing sent but the address,
/// `Accept` and `User-Agent: Renar/<version>`.
///
/// # Errors
/// The system's TLS setup couldn't be used.
pub fn client() -> reqwest::Result<Client> {
    let builder = Client::builder().user_agent(format!("Renar/{VERSION}"));
    // the copy in a browser asks no forge: its page is the newest by being loaded
    #[cfg(not(target_family = "wasm"))]
    let builder = builder.https_only(true).connect_timeout(CONNECT);
    builder.build()
}

/// The body of `address`, at most [`MAX_ANSWER_BYTES`]; else the reason in words fit for the log, without the address.
async fn small(client: &Client, address: &str) -> Result<Vec<u8>, String> {
    let request = client
        .get(address)
        .header("Accept", "application/json, text/plain");
    let answer = request
        .timeout(ANSWER)
        .send()
        .await
        .map_err(|error| reason(&error))?;
    if !answer.status().is_success() {
        return Err(format!("the server answered {}", answer.status().as_u16()));
    }
    let (mut body, mut chunks) = (Vec::new(), answer.bytes_stream());
    while let Some(chunk) = chunks
        .next()
        .await
        .transpose()
        .map_err(|error| reason(&error))?
    {
        body.extend_from_slice(&chunk);
        if body.len() > MAX_ANSWER_BYTES {
            return Err("the server's answer is too large".into());
        }
    }
    Ok(body)
}

fn reason(error: &reqwest::Error) -> String {
    if error.is_timeout() {
        "the server took too long to answer".into()
    } else if error.is_builder() || error.is_redirect() {
        "the server didn't use HTTPS".into()
    } else {
        "the connection failed".into()
    }
}

async fn text(client: &Client, address: &str) -> Result<String, String> {
    String::from_utf8(small(client, address).await?)
        .map_err(|_| "the server's answer is not text".into())
}

async fn release(
    client: &Client,
    address: &str,
    parse: fn(&Value) -> Result<ForgeRelease, super::forge_json::NotARelease>,
) -> Result<ForgeRelease, String> {
    let body = small(client, address).await?;
    let answer: Value =
        serde_json::from_slice(&body).map_err(|_| "the server's answer is not JSON")?;
    parse(&answer).map_err(|error| error.to_string())
}

/// The releases the forges answered with, in their order; one that couldn't be asked is only logged.
fn answered(asked: [(&str, Result<ForgeRelease, String>); 2]) -> Vec<ForgeRelease> {
    let mut releases = Vec::new();
    for (forge, answer) in asked {
        match answer {
            Ok(release) => releases.push(release),
            Err(reason) => {
                tracing::warn!(forge, %reason, "a forge couldn't be asked for the newest release");
            }
        }
    }
    releases
}

/// What the forges say to a copy at `current` that already offers the version `known`: `None` when the check failed,
/// also when only a part of it did and that part may be what would have named `known` or a newer one.
pub async fn check(
    client: &Client,
    current: &str,
    known: Option<&str>,
    keys: &[PublicKey],
) -> Option<Checked> {
    let asked = join(
        release(client, GITHUB, parse_github),
        release(client, GITLAB, parse_gitlab),
    )
    .await;
    let releases = answered([("GitHub", asked.0), ("GitLab", asked.1)]);
    let unasked = 2 - releases.len();
    if unasked == 2 {
        return None;
    }
    let mut found = first_proven(client, offered(releases, current), keys).await;
    found.unread |= unasked > 0;
    settled(found, known)
}

/// The first of `newer` whose proof holds; without one, the first reason why not.
async fn first_proven(client: &Client, newer: Vec<ForgeRelease>, keys: &[PublicKey]) -> Found {
    let mut checked = Checked {
        newest: newer.first().map(|release| release.version.clone()),
        ..Checked::default()
    };
    let mut unread = false;
    for release in newer {
        match prove(client, &release, keys).await {
            Ok(offer) => {
                checked.offer = Some(offer);
                checked.notice = None;
                break;
            }
            Err(notice) => {
                unread |= notice == Notice::CheckFailed;
                checked.notice = checked.notice.or(Some(notice));
            }
        }
    }
    Found { checked, unread }
}

/// What was found, or `None` when what couldn't be read decides: a release whose proof didn't come, with none to offer
/// in its place, or anything unread while the version `known` is on offer and nothing as new was found.
fn settled(found: Found, known: Option<&str>) -> Option<Checked> {
    let Found { checked, unread } = found;
    if !unread {
        return Some(checked);
    }
    let offer = checked.offer.as_ref().map(|offer| offer.version.as_str());
    let settles = match (known, offer) {
        (Some(known), Some(offer)) => !is_newer(known, offer),
        (Some(_), None) => false,
        (None, Some(_)) => true,
        (None, None) => checked.newest.is_none(),
    };
    settles.then_some(checked)
}

/// The releases a copy at `current` may take, newest first; on a tie the earlier forge's comes first. A release
/// that isn't final is never offered: this copy is final.
#[must_use]
pub fn offered(releases: Vec<ForgeRelease>, current: &str) -> Vec<ForgeRelease> {
    let mut newer: Vec<ForgeRelease> = releases
        .into_iter()
        .filter(|release| !release.prerelease && is_newer(&release.version, current))
        .collect();
    newer.sort_by_key(|release| std::cmp::Reverse(parts(&release.version)));
    newer
}

/// The proof for one release: its setup, `.b3` and `.minisig` must exist, and the statement must hold.
async fn prove(
    client: &Client,
    release: &ForgeRelease,
    keys: &[PublicKey],
) -> Result<Offer, Notice> {
    let file = setup_name(&release.version);
    let found = (
        release.asset(&file),
        release.asset(&format!("{file}.b3")),
        release.asset(&format!("{file}.minisig")),
    );
    let (Some(address), Some(b3), Some(minisig)) = found else {
        return Err(Notice::NoBuild);
    };
    let failed = |reason: String| {
        tracing::warn!(version = %release.version, %reason, "a release's proof couldn't be read");
        Notice::CheckFailed
    };
    if !address.starts_with("https://") {
        return Err(failed("the server didn't use HTTPS".into()));
    }
    let blake3 =
        parse_b3(&text(client, b3).await.map_err(failed)?).map_err(|why| failed(why.into()))?;
    let signature = text(client, minisig).await.map_err(failed)?;
    let statement = Statement {
        version: release.version.clone(),
        file: file.clone(),
        blake3: blake3.clone(),
    };
    if let Err(problem) = check_statement(&signature, &statement, keys) {
        tracing::error!(version = %release.version, %problem, "update not offered");
        return Err(Notice::Unsigned);
    }
    Ok(Offer {
        version: release.version.clone(),
        file,
        size: None,
        sha256: None,
        blake3,
        signature,
        address: address.to_owned(),
        notes: None,
    })
}

#[cfg(test)]
mod tests;
