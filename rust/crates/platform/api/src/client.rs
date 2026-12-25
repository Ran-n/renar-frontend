/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:13.000616
+ Revised: 	2026/12/25 14:19:33.863544
*/

//! The one client every request goes through: its session, its retries, and what the last writes were.

use std::sync::{Arc, OnceLock, PoisonError, RwLock};
use std::time::Duration;

use reqwest::header::{AUTHORIZATION, HeaderValue};
use reqwest::{Certificate, Client, Method, Request, StatusCode};
use tokio::sync::Notify;

use crate::call::{Answer, Bearer, Call};
use crate::flights::Flights;
use crate::session::{Memory, Writing};
use crate::{ApiError, token};

pub(crate) const BASE: &str = match option_env!("RENAR_API_URL") {
    Some(url) => url,
    None => "https://localhost:8443",
};
const EXTRA_CA: &[u8] = include_bytes!(concat!(env!("OUT_DIR"), "/extra_ca.pem"));
/// Waits before a read that didn't get through is sent again. A write never is: it may have got through.
const RETRIES: [Duration; 2] = [Duration::from_millis(500), Duration::from_millis(1500)];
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
    /// Whether the session outlives the app.
    saved: bool,
}

fn new_client(base: &str) -> Client {
    let mut builder = Client::builder()
        .timeout(Duration::from_secs(15))
        .connect_timeout(Duration::from_secs(5))
        .https_only(base.starts_with("https://"));
    if !EXTRA_CA.is_empty() {
        let extra = Certificate::from_pem(EXTRA_CA)
            .expect("RENAR_EXTRA_CA held a certificate when this was built");
        builder = builder.add_root_certificate(extra);
    }
    builder.build().expect("the bundled TLS setup is valid")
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
            base: RwLock::new(BASE.to_owned()),
            http: OnceLock::new(),
            memory: Memory::with_token(token::load()),
            flights: Flights::default(),
            returned: Notify::new(),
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
            saved: false,
        }))
    }

    /// Whether there is a session to try.
    #[must_use]
    pub fn has_session(&self) -> bool {
        self.memory().session().token.is_some()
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
        self.save(&token);
        self.memory().begin(Some(token));
    }

    /// Goes on with `token`, which the server gave in place of the session's.
    pub(crate) fn renew(&self, token: String) {
        self.save(&token);
        self.memory().renew(token);
    }

    fn save(&self, token: &str) {
        if self.0.saved {
            token::save(token);
        }
    }

    /// Says that the reader came back to the app, which may have slept: [`Self::listen`] then makes sure it still hears
    /// the server.
    pub fn note_return(&self) {
        self.0.returned.notify_one();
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
        let secure = address.trim().to_lowercase().starts_with("https://");
        secure || !BASE.starts_with("https://")
    }

    /// Sends requests to the server at `address` from now on. `false`, and nothing changes, when this build
    /// [may not use](Self::may_use) it.
    #[must_use]
    pub fn use_server(&self, address: &str) -> bool {
        if !Self::may_use(address) {
            return false;
        }
        let address = address.trim().trim_end_matches('/');
        let mut base = self.0.base.write().unwrap_or_else(PoisonError::into_inner);
        address.clone_into(&mut base);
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
    /// meanwhile (a password change), and answers [`ApiError::SessionOver`] when the session ended meanwhile.
    pub(crate) async fn exchange(
        &self,
        request: Request,
        bearer: Bearer<'_>,
    ) -> Result<Answer, ApiError> {
        let _writing = self.note_write(&request);
        let before = self.memory().session();
        let mut token = match bearer {
            Bearer::Session => before.token.clone(),
            Bearer::Nobody => None,
            Bearer::Proof(proof) => Some(proof.to_owned()),
        };
        let spare = request.try_clone();
        let mut answer = self.send(request, token.as_deref()).await;
        if !matches!(bearer, Bearer::Session) {
            return answer;
        }
        let now = self.memory().session();
        let replaced = now.number == before.number && now.token.is_some() && now.token != token;
        if let (true, true, Some(spare)) = (replaced, refuses_session(&answer), spare) {
            token.clone_from(&now.token);
            answer = self.send(spare, token.as_deref()).await;
        }
        let now = self.memory().session();
        if now.number != before.number || (refuses_session(&answer) && now.token != token) {
            return Err(ApiError::SessionOver);
        }
        answer
    }

    fn note_write(&self, request: &Request) -> Option<Writing<'_>> {
        (request.method() != Method::GET).then(|| self.memory().writing())
    }

    async fn send(&self, mut request: Request, token: Option<&str>) -> Result<Answer, ApiError> {
        let headers = request.headers_mut();
        let bearer = token.and_then(|token| HeaderValue::from_str(&format!("Bearer {token}")).ok());
        if let Some(mut bearer) = bearer {
            bearer.set_sensitive(true);
            headers.insert(AUTHORIZATION, bearer);
        }
        if let Some(minutes) = clock() {
            headers.insert(CLOCK, HeaderValue::from(minutes));
        }
        let retries = if request.method() == Method::GET {
            &RETRIES[..]
        } else {
            &[]
        };
        for wait in retries {
            let Some(copy) = request.try_clone() else {
                break;
            };
            match self.once(copy).await {
                Err(ApiError::Unreachable) => tokio::time::sleep(*wait).await,
                settled => return settled,
            }
        }
        self.once(request).await
    }

    async fn once(&self, request: Request) -> Result<Answer, ApiError> {
        let answer = self.http().execute(request).await?;
        Ok(Answer {
            status: answer.status(),
            path: answer.url().path().to_owned(),
            headers: answer.headers().clone(),
            body: answer.bytes().await?.to_vec(),
        })
    }
}

fn refuses_session(answer: &Result<Answer, ApiError>) -> bool {
    matches!(answer, Ok(answer) if answer.status == StatusCode::UNAUTHORIZED)
}
