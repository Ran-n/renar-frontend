/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:13.000616
+ Revised: 	2026/12/29 21:51:38.059547
*/

//! The one client every request goes through: its session, its retries, and what the last writes were.

use std::sync::{Arc, OnceLock, PoisonError, RwLock};
use std::time::Duration;

use futures_util::StreamExt;
use renar_platform_vault::rehearsal;
use reqwest::header::{AUTHORIZATION, HeaderValue};
use reqwest::{Client, Method, Request, Response, StatusCode};
use tokio::sync::Notify;

use crate::call::{Answer, Bearer, Call, Errand, FILE};
use crate::flights::Flights;
use crate::session::{Memory, Write, Writing};
use crate::{ApiError, token};

const BASE: &str = match option_env!("RENAR_API_URL") {
    Some(url) => url,
    None => "https://localhost:8443",
};
#[cfg(not(target_family = "wasm"))]
const EXTRA_CA: &[u8] = include_bytes!(concat!(env!("OUT_DIR"), "/extra_ca.pem"));
/// Waits before a read that didn't get through is sent again. A write never is: it may have got through.
const RETRIES: [Duration; 2] = [Duration::from_millis(500), Duration::from_millis(1500)];
/// A connection that brings nothing for this long is dead.
const QUIET: Duration = Duration::from_secs(15);
/// The longest an ordinary answer may take, however steadily it comes; a file has a time of its own.
#[cfg(not(target_family = "wasm"))]
const WHOLE: Duration = Duration::from_mins(2);
/// Minutes east of UTC on the reader's clock, which decides the day a watch counts for.
const CLOCK: &str = "x-utc-offset";

/// The server, as the signed-in reader sees it. Cheap to clone.
#[derive(Clone)]
pub struct Api(Arc<Inner>);

struct Inner {
    base: RwLock<String>,
    http: OnceLock<Client>,
    memory: Memory,
    flights: Flights,
    /// The reader came back to the app.
    returned: Notify,
    /// What the server didn't answer before, it may answer now.
    again: Notify,
    /// Whether the session outlives the app.
    saved: bool,
}

/// The server this copy opens with: the one it was built for, or the one a test gave it.
fn first_server() -> &'static str {
    rehearsal::server().unwrap_or(BASE)
}

/// The browser's own: it holds the connections, the certificates and the whole time of an answer is bounded by
/// [`QUIET`] alone.
#[cfg(target_family = "wasm")]
fn new_client(_base: &str) -> Client {
    Client::new()
}

#[cfg(not(target_family = "wasm"))]
fn new_client(base: &str) -> Client {
    let mut builder = Client::builder()
        .timeout(WHOLE)
        .connect_timeout(Duration::from_secs(5))
        .https_only(is_secure(base));
    if !EXTRA_CA.is_empty() {
        let extra = reqwest::Certificate::from_pem(EXTRA_CA)
            .expect("RENAR_EXTRA_CA held a certificate when this was built");
        builder = builder.add_root_certificate(extra);
    }
    builder.build().expect("the bundled TLS setup is valid")
}

/// Whether `address` is an https one, however it is typed.
fn is_secure(address: &str) -> bool {
    let scheme = address.trim().split_once("://").map(|(scheme, _)| scheme);
    scheme.is_some_and(|scheme| scheme.eq_ignore_ascii_case("https"))
}

/// Minutes east of UTC now, or `None` when the device can't tell its time zone.
fn clock() -> Option<i32> {
    let zone = jiff::tz::TimeZone::try_system()
        .inspect_err(|error| tracing::warn!(%error, "this device can't tell its time zone"))
        .ok()?;
    Some(zone.to_offset(jiff::Timestamp::now()).seconds() / 60)
}

impl Api {
    /// The server with the saved session, if any. `server` is another address to use, where [`Self::use_server`] would
    /// take it. Makes no request.
    #[must_use]
    pub fn open(server: Option<&str>) -> Self {
        let api = Self(Arc::new(Inner {
            base: RwLock::new(first_server().to_owned()),
            http: OnceLock::new(),
            memory: Memory::with_token(token::load()),
            flights: Flights::default(),
            returned: Notify::new(),
            again: Notify::new(),
            saved: true,
        }));
        if server.is_some_and(|server| !api.use_server(server)) {
            tracing::warn!("the saved server's address isn't https, so it isn't used");
        }
        api
    }

    /// A server at `base` with a session that is never saved: for tests.
    #[must_use]
    pub fn at(base: &str, token: Option<&str>) -> Self {
        Self(Arc::new(Inner {
            base: RwLock::new(base.to_owned()),
            http: OnceLock::new(),
            memory: Memory::with_token(token.map(str::to_owned)),
            flights: Flights::default(),
            returned: Notify::new(),
            again: Notify::new(),
            saved: false,
        }))
    }

    /// Whether there is a session to try.
    #[must_use]
    pub fn has_session(&self) -> bool {
        self.memory().session().token.is_some()
    }

    /// The number of the session: another one after each sign-in and each sign-out, and the same when the password changes.
    #[must_use]
    pub fn session_number(&self) -> u64 {
        self.memory().session().number
    }

    /// Whether a write of this session is under way or has just ended: the server then tells every device of the
    /// account, this one too, about a change its screen already shows.
    #[must_use]
    pub fn wrote_recently(&self) -> bool {
        self.memory().wrote_recently()
    }

    /// How many writes are under way: closing the app now would lose them.
    #[must_use]
    pub fn writes_under_way(&self) -> u32 {
        self.memory().writes()
    }

    /// A number that grows with each write that moves what Home and the stats show: they are read again when it did.
    #[must_use]
    pub fn home_version(&self) -> u64 {
        self.memory().home()
    }

    /// Forgets the session, here and on disk. Answers still on their way are dropped.
    pub fn sign_out(&self) {
        if self.0.saved {
            token::forget();
        }
        self.memory().begin(None);
    }

    /// Starts the session of `token`.
    pub(crate) fn enter(&self, token: String) {
        self.save(token.clone());
        self.memory().begin(Some(token));
    }

    /// Goes on with `token`, which the server gave in place of the session's.
    pub(crate) fn renew(&self, token: String) {
        self.save(token.clone());
        self.memory().renew(token);
    }

    fn save(&self, token: String) {
        if self.0.saved {
            token::save(token);
        }
    }

    /// Says that the reader came back to the app, which may have slept: [`Self::listen`] then makes sure it still hears
    /// the server.
    pub fn note_return(&self) {
        self.0.returned.notify_one();
        self.note_again();
    }

    /// Says that the server may answer what it didn't before.
    pub(crate) fn note_again(&self) {
        self.0.again.notify_one();
    }

    /// Waits until what the server didn't answer is worth asking for again: its line is back after it was lost, or the
    /// reader came back to the app. For one caller; what happened since it last waited counts, once.
    pub async fn worth_asking_again(&self) {
        self.0.again.notified().await;
    }

    /// Waits for the reader to come back to the app.
    pub(crate) async fn returned(&self) {
        self.0.returned.notified().await;
    }

    pub(crate) fn memory(&self) -> &Memory {
        &self.0.memory
    }

    pub(crate) fn flights(&self) -> &Flights {
        &self.0.flights
    }

    /// The address requests go to.
    #[must_use]
    pub fn address(&self) -> String {
        let base = self.0.base.read();
        base.unwrap_or_else(PoisonError::into_inner).clone()
    }

    /// Whether this build may talk to the server at `address`: only one made for a plain-http server may use another.
    #[must_use]
    pub fn may_use(address: &str) -> bool {
        is_secure(address) || !is_secure(first_server())
    }

    /// Sends requests to the server at `address` from now on. `false`, and nothing changes, when this build
    /// [may not use](Self::may_use) it.
    #[must_use]
    pub fn use_server(&self, address: &str) -> bool {
        if !Self::may_use(address) {
            return false;
        }
        let address = address.trim().trim_end_matches('/');
        let address = match address.split_once("://") {
            Some((scheme, rest)) => format!("{}://{rest}", scheme.to_lowercase()),
            None => address.to_owned(),
        };
        let mut base = self.0.base.write().unwrap_or_else(PoisonError::into_inner);
        *base = address;
        true
    }

    pub(crate) fn http(&self) -> &Client {
        self.0.http.get_or_init(|| new_client(&self.address()))
    }

    pub(crate) fn call(&self, method: Method, path: &str) -> Call<'_> {
        let request = self
            .http()
            .request(method, format!("{}{path}", self.address()));
        Call::new(self, request)
    }

    pub(crate) fn get(&self, path: &str) -> Call<'_> {
        self.call(Method::GET, path).reads()
    }

    /// Sends `request` and reads the whole answer. A session's request is sent again when its token was replaced
    /// meanwhile (a password change), and answers [`ApiError::SessionOver`] when the session ended meanwhile. The server
    /// refuses the old token before the new one is here, so a refusal waits for a change that is under way.
    pub(crate) async fn exchange(
        &self,
        request: Request,
        (bearer, errand): (Bearer<'_>, Errand),
    ) -> Result<Answer, ApiError> {
        let _writing = (errand == Errand::Write).then(|| self.note_write(&request));
        let before = self.memory().session();
        let mut token = match bearer {
            Bearer::Session | Bearer::Renewal => before.token.clone(),
            Bearer::Nobody => None,
            Bearer::Proof(proof) => Some(proof.to_owned()),
        };
        let spare = request.try_clone();
        let mut answer = self.send(request, (token.as_deref(), errand)).await;
        if !matches!(bearer, Bearer::Session | Bearer::Renewal) {
            return answer;
        }
        if matches!(bearer, Bearer::Session)
            && refuses_session(&answer)
            && let Some(new) = self.memory().renewed(&before).await
            && let Some(spare) = spare
        {
            answer = self.send(spare, (Some(&new), errand)).await;
            token = Some(new);
        }
        let now = self.memory().session();
        if now.number != before.number || (refuses_session(&answer) && now.token != token) {
            return Err(ApiError::SessionOver);
        }
        answer
    }

    fn note_write(&self, request: &Request) -> Writing<'_> {
        self.memory().writing(if sends_a_file(request) {
            Write::File
        } else {
            Write::Change
        })
    }

    async fn send(
        &self,
        mut request: Request,
        (token, errand): (Option<&str>, Errand),
    ) -> Result<Answer, ApiError> {
        let headers = request.headers_mut();
        let bearer = token.and_then(|token| HeaderValue::from_str(&format!("Bearer {token}")).ok());
        if let Some(mut bearer) = bearer {
            bearer.set_sensitive(true);
            headers.insert(AUTHORIZATION, bearer);
        }
        if let Some(minutes) = clock() {
            headers.insert(CLOCK, HeaderValue::from(minutes));
        }
        // a file's time is long: who asked for it asks again
        let retries = if errand == Errand::Read && request.timeout().is_none() {
            &RETRIES[..]
        } else {
            &[]
        };
        // boxed: every screen's work holds its requests, and would grow by the whole of each
        for wait in retries {
            let Some(copy) = request.try_clone() else {
                break;
            };
            match Box::pin(self.once(copy)).await {
                Err(ApiError::Unreachable) => renar_platform_time::sleep(*wait).await,
                settled => return settled,
            }
        }
        Box::pin(self.once(request)).await
    }

    async fn once(&self, request: Request) -> Result<Answer, ApiError> {
        // a file on its way to the server is no silence: only its whole time ends it
        let quiet = if sends_a_file(&request) { FILE } else { QUIET };
        let answer = renar_platform_time::timeout(quiet, self.http().execute(request)).await;
        let answer = answer.map_err(|_| silent())??;
        Ok(Answer {
            status: answer.status(),
            path: answer.url().path().to_owned(),
            headers: answer.headers().clone(),
            body: body_of(answer, QUIET).await?,
        })
    }
}

fn sends_a_file(request: &Request) -> bool {
    (request.body()).is_some_and(|body| body.as_bytes().is_none())
}

/// The whole body of `answer`, unless nothing of it comes for `quiet`.
async fn body_of(answer: Response, quiet: Duration) -> Result<Vec<u8>, ApiError> {
    let (mut body, mut pieces) = (Vec::new(), answer.bytes_stream());
    loop {
        let piece = renar_platform_time::timeout(quiet, pieces.next()).await;
        match piece.map_err(|_| silent())?.transpose()? {
            Some(piece) => body.extend_from_slice(&piece),
            None => return Ok(body),
        }
    }
}

fn silent() -> ApiError {
    tracing::warn!("the server went silent");
    ApiError::Unreachable
}

fn refuses_session(answer: &Result<Answer, ApiError>) -> bool {
    matches!(answer, Ok(answer) if answer.status == StatusCode::UNAUTHORIZED)
}

#[cfg(test)]
mod tests {
    use std::io::{Read, Write};
    use std::net::TcpListener;
    use std::time::Duration;

    use super::{Api, Client, body_of};
    use crate::ApiError;

    const PAUSE: Duration = Duration::from_millis(100);

    /// The address of a server that sends one answer of five letters with a [`PAUSE`] before each, and `last` before
    /// the fifth.
    fn slow_server(last: Duration) -> String {
        let listener = TcpListener::bind("127.0.0.1:0").expect("a free port");
        let address = listener.local_addr().expect("its address");
        std::thread::spawn(move || {
            let (mut line, _) = listener.accept().expect("a request");
            let _ = line.read(&mut [0; 1024]).expect("read");
            line.write_all(b"HTTP/1.1 200 OK\r\ncontent-length: 5\r\n\r\n")
                .expect("sent");
            for pause in [PAUSE, PAUSE, PAUSE, PAUSE, last] {
                std::thread::sleep(pause);
                // the reader may be gone by then
                drop(line.write_all(b"x"));
            }
        });
        format!("http://{address}")
    }

    async fn body_from(server: &str) -> Result<Vec<u8>, ApiError> {
        let answer = Client::new().get(server).send().await.expect("an answer");
        body_of(answer, PAUSE * 4).await
    }

    #[tokio::test]
    async fn a_slow_answer_comes_whole_and_a_silent_one_ends() {
        let steady = slow_server(PAUSE);
        assert_eq!(body_from(&steady).await, Ok(b"xxxxx".to_vec()));
        let silent = slow_server(PAUSE * 20);
        assert_eq!(body_from(&silent).await, Err(ApiError::Unreachable));
    }

    #[test]
    fn an_address_typed_in_capitals_is_the_same_server_and_as_secure() {
        let api = Api::at("https://renar.example", None);
        assert!(api.use_server(" HTTPS://api.example.org/ "));
        assert_eq!(api.address(), "https://api.example.org");
        assert!(super::is_secure("HTTPS://api.example.org"));
        assert!(!super::is_secure("http://https.example.org"));
        assert!(!super::is_secure("https"));
    }
}
