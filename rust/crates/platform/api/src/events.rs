/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:38:05.786595
+ Revised: 	2026/12/29 21:51:38.087444
*/

//! The server's news: one open stream a session, which names what changed on any of the reader's devices.

mod lines;

use renar_platform_time::{Instant, SystemTime};
use std::hash::{BuildHasher, RandomState};
use std::pin::pin;
use std::time::Duration;

use futures_util::StreamExt;
use futures_util::future::{Either, select};
use reqwest::header::AUTHORIZATION;
use reqwest::{Response, StatusCode};

use crate::{Api, ApiError};
use lines::Lines;

/// The server says something at least every 25 seconds: a stream quiet for this long is dead (a phone that slept).
const QUIET: Duration = Duration::from_mins(1);
/// The same when the reader comes back to the app: a phone's sleep doesn't count for [`QUIET`].
const QUIET_AT_RETURN: Duration = Duration::from_secs(30);
/// A reader who comes back isn't kept waiting longer than this for a line that is slow to open.
const PATIENCE: Duration = Duration::from_secs(4);
/// Without a line for this long, what the screens under the open one show may be old.
const OLD: Duration = Duration::from_mins(2);
const FIRST_WAIT: Duration = Duration::from_secs(2);
const LONGEST_WAIT: Duration = Duration::from_mins(1);
/// A line that held this long was a good one. One that closes sooner is a server in trouble, asked less and less.
const HELD: Duration = Duration::from_secs(30);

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
    /// The reader came back to the app, and no line opens: anything may have changed meanwhile.
    Unheard,
}

/// How a connection ended.
enum End {
    /// The session is over: no more news for it.
    SignedOut,
    /// It was open this long and closed.
    Closed(Duration),
    /// It never opened.
    Failed,
    /// It was dead when the reader came back.
    Dead,
}

/// What a new connection has to make up for.
#[derive(Clone, Copy, Default)]
struct Owed {
    /// One before it was lost, or never opened.
    reconnected: bool,
    /// The reader came back to the app, and wasn't answered yet.
    returned: bool,
}

impl Api {
    /// Hands each of the server's events to `heard` until the session ends, connecting again when the line drops. Start
    /// it once a session; dropping it closes the stream.
    pub async fn listen(&self, heard: impl FnMut(Event)) {
        self.listen_pausing(heard, renar_platform_time::sleep).await;
    }

    /// [`Self::listen`], with `rest` for the waits between two connections.
    async fn listen_pausing<Rest: Future<Output = ()>>(
        &self,
        mut heard: impl FnMut(Event),
        rest: impl Fn(Duration) -> Rest,
    ) {
        let session = self.memory().session().number;
        let (mut wait, mut owed) = (FIRST_WAIT, Owed::default());
        self.memory().lost_line();
        while self.has_session() && self.memory().session().number == session {
            let end = self.hear(&mut heard, &mut owed).await;
            owed.reconnected = true;
            match end {
                End::SignedOut => {
                    tracing::info!("the server's news refused this session");
                    return;
                }
                End::Closed(held) if held >= HELD => wait = FIRST_WAIT,
                End::Closed(_) | End::Failed => {}
                End::Dead => {
                    (wait, owed.returned) = (FIRST_WAIT, true);
                    continue;
                }
            }
            let pause = spread(wait, RandomState::new().hash_one(session));
            tracing::info!(?pause, "the server's news ended; connecting again");
            let pause = pin!(rest(pause));
            if let Either::Right(_) = select(pause, pin!(self.returned())).await {
                owed.returned = true;
            }
            wait = (wait * 2).min(LONGEST_WAIT);
        }
    }

    /// One connection, until it ends.
    async fn hear(&self, heard: &mut impl FnMut(Event), owed: &mut Owed) -> End {
        let stream = match self.open_line(heard, owed).await {
            Ok(stream) => stream,
            Err(end) => return end,
        };
        self.memory().opened_line();
        owed.returned = false;
        if owed.reconnected {
            self.pass_on(Event::Reconnected, heard);
            self.note_again();
        }
        let end = self.follow_line(stream, heard).await;
        self.memory().lost_line();
        end
    }

    /// Opens a connection. A reader who came back, before or meanwhile, is answered without it when it is slow or fails.
    async fn open_line(
        &self,
        heard: &mut impl FnMut(Event),
        owed: &mut Owed,
    ) -> Result<Response, End> {
        let mut opening = pin!(self.stream());
        let answer = loop {
            match select(opening.as_mut(), pin!(self.nudge(*owed))).await {
                Either::Left((answer, _)) => break answer,
                Either::Right(_) if owed.returned => self.answer_return(heard, owed),
                Either::Right(_) => owed.returned = true,
            }
        };
        match answer {
            Ok(stream) if stream.status() == StatusCode::UNAUTHORIZED => {
                return Err(End::SignedOut);
            }
            Ok(stream) if stream.status().is_success() => return Ok(stream),
            Ok(refused) => {
                let status = refused.status().as_u16();
                tracing::warn!(status, "could not open the server's news");
            }
            Err(error) => tracing::warn!(%error, "could not reach the server's news"),
        }
        if owed.returned {
            self.answer_return(heard, owed);
        }
        Err(End::Failed)
    }

    /// Ends when the reader comes back; for one who is back already, when they have waited enough.
    async fn nudge(&self, owed: Owed) {
        if owed.returned {
            renar_platform_time::sleep(PATIENCE).await;
        } else {
            self.returned().await;
        }
    }

    fn answer_return(&self, heard: &mut impl FnMut(Event), owed: &mut Owed) {
        owed.returned = false;
        self.pass_on(Event::Unheard, heard);
    }

    /// Hands on what an open connection brings, until it ends.
    async fn follow_line(&self, stream: Response, heard: &mut impl FnMut(Event)) -> End {
        let (mut pieces, mut lines) = (stream.bytes_stream(), Lines::default());
        let (opened, mut last) = (Instant::now(), SystemTime::now());
        loop {
            let piece = pin!(renar_platform_time::timeout(QUIET, pieces.next()));
            match select(piece, pin!(self.returned())).await {
                Either::Left((Ok(Some(Ok(piece))), _)) => {
                    last = SystemTime::now();
                    let events = lines.events(&piece).into_iter();
                    events.for_each(|event| self.pass_on(event, heard));
                }
                Either::Left(_) => return End::Closed(opened.elapsed()),
                Either::Right(_) if is_dead(last, SystemTime::now()) => return End::Dead,
                Either::Right(_) => heard(Event::Returned),
            }
        }
    }

    /// Whether the server's news haven't been heard for some minutes, so screens that were left may show old things.
    #[must_use]
    pub fn has_missed_news(&self) -> bool {
        self.memory().without_line().is_some_and(|long| long > OLD)
    }

    /// Says that every screen is being brought up to date: the minutes without news count from now.
    pub fn note_caught_up(&self) {
        self.memory().caught_up();
    }

    /// Hands `event`, a change, to `heard`: what is asked for because of it must not come from before it.
    fn pass_on(&self, event: Event, heard: &mut impl FnMut(Event)) {
        self.memory().note_change();
        heard(event);
    }

    /// The server's answer to opening a connection. One refused because the token was replaced meanwhile is asked for
    /// again with the new one.
    async fn stream(&self) -> Result<Response, ApiError> {
        loop {
            let session = self.memory().session();
            let token = session.token.as_deref().unwrap_or_default();
            let answer = self.stream_as(token).await?;
            let refused = answer.status() == StatusCode::UNAUTHORIZED;
            if !refused || self.memory().renewed(&session).await.is_none() {
                return Ok(answer);
            }
        }
    }

    async fn stream_as(&self, token: &str) -> Result<Response, ApiError> {
        let request = self
            .http()
            .get(format!("{}/events", self.address()))
            .header(AUTHORIZATION, format!("Bearer {token}"));
        // the client's whole time is for answers that end; a browser's has none
        #[cfg(not(target_family = "wasm"))]
        let request = request.timeout(Duration::MAX);
        let opening = renar_platform_time::timeout(QUIET, request.send()).await;
        opening
            .map_err(|_| ApiError::Unreachable)?
            .map_err(ApiError::from)
    }
}

/// Between half of `wait` and all of it, as `chance` has it: when a server comes back, its readers don't all ask at once.
fn spread(wait: Duration, chance: u64) -> Duration {
    let part = u32::try_from(chance % 1000).unwrap_or_default();
    wait / 2 + wait / 2 * part / 1000
}

/// Whether a line last heard at `last` is dead at `now`. A clock set back tells nothing, so it counts as dead.
fn is_dead(last: SystemTime, now: SystemTime) -> bool {
    now.duration_since(last)
        .map_or(true, |quiet| quiet > QUIET_AT_RETURN)
}

#[cfg(test)]
mod tests {
    use renar_platform_time::SystemTime;
    use std::future::pending;
    use std::time::Duration;

    use futures_util::future::join;
    use tokio::sync::Notify;
    use wiremock::matchers::path;
    use wiremock::{Mock, MockServer, ResponseTemplate};

    use super::{Event, is_dead, spread};
    use crate::Api;

    /// What is heard when the line answers with each of `statuses` in turn, and the reader comes back in each of the two
    /// waits. Those never end by themselves.
    async fn heard_on_coming_back(statuses: [u16; 3]) -> Vec<Event> {
        let server = MockServer::start().await;
        for status in statuses {
            Mock::given(path("/events"))
                .respond_with(ResponseTemplate::new(status))
                .up_to_n_times(1)
                .mount(&server)
                .await;
        }
        let api = Api::at(&server.uri(), Some("token"));
        let (waits, mut heard) = (Notify::new(), Vec::new());
        let coming_back = async {
            for _ in 0..2 {
                waits.notified().await;
                api.note_return();
            }
        };
        let rest = |_| async {
            waits.notify_one();
            pending::<()>().await;
        };
        let listening = api.listen_pausing(|event| heard.push(event), rest);
        // longer than any computer takes, and no part of what is tested
        let ended =
            renar_platform_time::timeout(Duration::from_secs(20), join(listening, coming_back));
        assert!(ended.await.is_ok(), "it waited in spite of the return");
        heard
    }

    #[tokio::test]
    async fn a_reader_who_comes_back_does_not_wait_for_the_next_try() {
        let heard = heard_on_coming_back([503, 200, 401]).await;
        assert_eq!(heard, [Event::Reconnected]);
    }

    #[tokio::test]
    async fn a_reader_who_comes_back_is_answered_when_no_line_opens() {
        let heard = heard_on_coming_back([503, 503, 401]).await;
        assert_eq!(heard, [Event::Unheard]);
    }

    #[test]
    fn a_wait_is_spread_over_its_second_half() {
        let wait = Duration::from_secs(8);
        assert_eq!(spread(wait, 0), Duration::from_secs(4));
        assert_eq!(spread(wait, 2500), Duration::from_secs(6));
        for chance in 0..2000 {
            assert!((wait / 2..wait).contains(&spread(wait, chance)));
        }
    }

    #[test]
    fn a_line_is_dead_after_missing_a_heartbeat_or_when_the_clock_went_back() {
        let last = SystemTime::now();
        assert!(!is_dead(last, last + Duration::from_secs(26)));
        assert!(is_dead(last, last + Duration::from_secs(31)));
        assert!(is_dead(last, last - Duration::from_secs(1)));
    }
}
