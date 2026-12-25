/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:38:05.786595
+ Revised: 	2026/12/25 02:17:12.061227
*/

//! The server's news: one open stream a session, which names what changed on any of the reader's devices.

use std::pin::pin;
use std::time::{Duration, SystemTime};

use futures_util::StreamExt;
use futures_util::future::{Either, select};
use reqwest::StatusCode;
use reqwest::header::AUTHORIZATION;

use crate::{Api, ApiError};

/// The server says something at least every 25 seconds: a stream quiet for this long is dead (a phone that slept).
const QUIET: Duration = Duration::from_mins(1);
/// The same when the reader comes back to the app: a phone's sleep doesn't count for [`QUIET`].
const QUIET_AT_RETURN: Duration = Duration::from_secs(30);
const FIRST_WAIT: Duration = Duration::from_secs(2);
const LONGEST_WAIT: Duration = Duration::from_mins(1);

/// What changed.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum Event {
    /// The library: a status, a watch, a rating, an entry.
    Library,
    /// A setting that changes how the app looks or speaks.
    Settings,
    /// A comment or a review.
    Comments,
    /// A notification came.
    Notifications,
    /// The reader earned a badge.
    Badge,
    /// The line was down and is back: anything may have changed meanwhile.
    Reconnected,
    /// The reader came back to the app, and the line held.
    Returned,
}

impl Event {
    fn named(name: &str) -> Option<Self> {
        Some(match name {
            "library_changed" => Self::Library,
            "settings_changed" => Self::Settings,
            "comment_changed" => Self::Comments,
            "notification_changed" => Self::Notifications,
            "badge_earned" => Self::Badge,
            _ => return None,
        })
    }
}

/// How a connection ended.
enum End {
    /// The session is over: no more news for it.
    SignedOut,
    /// It was open and closed.
    Closed,
    /// It never opened.
    Failed,
    /// It was dead when the reader came back.
    Dead,
}

/// Whether a connection follows one that was lost.
#[derive(Clone, Copy, PartialEq, Eq)]
enum Again {
    No,
    Yes,
}

/// Cuts the lines out of a stream that arrives in pieces.
#[derive(Default)]
struct Lines(Vec<u8>);

impl Lines {
    /// The events `piece` completes. Other lines (heartbeats, empty data) are passed over.
    fn events(&mut self, piece: &[u8]) -> Vec<Event> {
        self.0.extend_from_slice(piece);
        let Some(end) = self.0.iter().rposition(|&byte| byte == b'\n') else {
            return Vec::new();
        };
        let whole: Vec<u8> = self.0.drain(..=end).collect();
        String::from_utf8_lossy(&whole)
            .lines()
            .filter_map(|line| Event::named(line.strip_prefix("event:")?.trim()))
            .collect()
    }
}

impl Api {
    /// Hands each of the server's events to `heard` until the session ends, connecting again when the line drops. Start
    /// it once a session; dropping it closes the stream.
    pub async fn listen(&self, mut heard: impl FnMut(Event)) {
        let session = self.memory().session().number;
        let (mut wait, mut again) = (FIRST_WAIT, Again::No);
        while self.has_session() && self.memory().session().number == session {
            match self.hear(&mut heard, again).await {
                End::SignedOut => {
                    tracing::info!("the server's news refused this session");
                    return;
                }
                End::Closed => wait = FIRST_WAIT,
                End::Failed => {}
                End::Dead => {
                    (wait, again) = (FIRST_WAIT, Again::Yes);
                    continue;
                }
            }
            tracing::info!(
                seconds = wait.as_secs(),
                "the server's news ended; connecting again"
            );
            select(pin!(tokio::time::sleep(wait)), pin!(self.returned())).await;
            wait = (wait * 2).min(LONGEST_WAIT);
            again = Again::Yes;
        }
    }

    /// One connection, until it ends; `again` when it isn't the first.
    async fn hear(&self, heard: &mut impl FnMut(Event), again: Again) -> End {
        let stream = match self.stream().await {
            Ok(stream) if stream.status() == StatusCode::UNAUTHORIZED => return End::SignedOut,
            Ok(stream) if stream.status().is_success() => stream,
            Ok(refused) => {
                let status = refused.status().as_u16();
                tracing::warn!(status, "could not open the server's news");
                return End::Failed;
            }
            Err(_) => return End::Failed,
        };
        if again == Again::Yes {
            heard(Event::Reconnected);
        }
        let (mut pieces, mut lines) = (stream.bytes_stream(), Lines::default());
        let mut last = SystemTime::now();
        loop {
            let piece = pin!(tokio::time::timeout(QUIET, pieces.next()));
            match select(piece, pin!(self.returned())).await {
                Either::Left((Ok(Some(Ok(piece))), _)) => {
                    last = SystemTime::now();
                    lines.events(&piece).into_iter().for_each(&mut *heard);
                }
                Either::Left(_) => return End::Closed,
                Either::Right(_) if is_dead(last, SystemTime::now()) => return End::Dead,
                Either::Right(_) => heard(Event::Returned),
            }
        }
    }

    async fn stream(&self) -> Result<reqwest::Response, ApiError> {
        let token = self.memory().session().token.unwrap_or_default();
        let request = self
            .http()
            .get(format!("{}/events", self.address()))
            .header(AUTHORIZATION, format!("Bearer {token}"))
            .timeout(Duration::MAX);
        let opening = tokio::time::timeout(QUIET, request.send()).await;
        opening
            .map_err(|_| ApiError::Unreachable)?
            .map_err(ApiError::from)
    }
}

/// Whether a line last heard at `last` is dead at `now`. A clock set back tells nothing, so it counts as dead.
fn is_dead(last: SystemTime, now: SystemTime) -> bool {
    now.duration_since(last)
        .map_or(true, |quiet| quiet > QUIET_AT_RETURN)
}

#[cfg(test)]
mod tests {
    use std::time::{Duration, SystemTime};

    use super::{Event, Lines, is_dead};

    #[test]
    fn a_line_is_dead_after_missing_a_heartbeat_or_when_the_clock_went_back() {
        let last = SystemTime::now();
        assert!(!is_dead(last, last + Duration::from_secs(26)));
        assert!(is_dead(last, last + Duration::from_secs(31)));
        assert!(is_dead(last, last - Duration::from_secs(1)));
    }

    #[test]
    fn an_event_is_heard_once_however_the_stream_is_cut() {
        let sent = b": heartbeat\n\nevent: library_changed\ndata: {}\n\nevent: new_kind\n\nevent: badge_earned\r\n\n";
        for size in 1..=sent.len() {
            let mut lines = Lines::default();
            let heard: Vec<_> = sent
                .chunks(size)
                .flat_map(|piece| lines.events(piece))
                .collect();
            assert_eq!(heard, [Event::Library, Event::Badge], "in pieces of {size}");
        }
    }
}
