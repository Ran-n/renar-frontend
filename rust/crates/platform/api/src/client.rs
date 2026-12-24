/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:13.000616
+ Revised: 	2026/12/24 09:41:13.000616
*/

//! The requests the screens make.

use std::sync::{Arc, OnceLock, RwLock};
use std::time::Duration;

use renar_model_library::{
    Comment, Credits, Details, Entry, Episode, Kind, Ratings, Status, User, Watched,
};
use reqwest::{Certificate, Client, RequestBuilder, StatusCode};
use serde::Deserialize;
use serde::de::DeserializeOwned;

use crate::{ApiError, token};

const BASE: &str = match option_env!("RENAR_API_URL") {
    Some(url) => url,
    None => "https://localhost:8443",
};
const EXTRA_CA: &[u8] = include_bytes!(concat!(env!("OUT_DIR"), "/extra_ca.pem"));
/// Entries asked for at a time: what the server allows a free account.
pub const PAGE: usize = 60;
const COMMENTS: usize = 20;

/// What the Library shows.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct LibraryFilter {
    /// Only this kind.
    pub kind: Option<Kind>,
    /// Only this status.
    pub status: Option<Status>,
    /// Only titles matching this.
    pub search: String,
    /// Only favourites.
    pub favorites: bool,
}

/// The server, as the signed-in reader sees it. Cheap to clone.
#[derive(Clone)]
pub struct Api {
    http: Arc<OnceLock<Client>>,
    token: Arc<RwLock<Option<String>>>,
}

#[derive(Deserialize)]
struct Token {
    access_token: String,
}

#[derive(Deserialize)]
struct Unread {
    count: u32,
}

fn new_client() -> Client {
    let mut builder = Client::builder()
        .timeout(Duration::from_secs(15))
        .connect_timeout(Duration::from_secs(5));
    if !EXTRA_CA.is_empty() {
        let extra = Certificate::from_pem(EXTRA_CA)
            .expect("RENAR_EXTRA_CA held a certificate when this was built");
        builder = builder.add_root_certificate(extra);
    }
    builder.build().expect("the bundled TLS setup is valid")
}

impl Api {
    /// The server with the saved session, if any. Makes no request.
    #[must_use]
    pub fn open() -> Self {
        Self {
            http: Arc::default(),
            token: Arc::new(RwLock::new(token::load())),
        }
    }

    /// Whether there is a session to try.
    #[must_use]
    pub fn has_session(&self) -> bool {
        self.current_token().is_some()
    }

    /// The full address of a picture the server named by its path.
    #[must_use]
    pub fn picture(path: &str) -> String {
        if path.starts_with('/') {
            format!("{BASE}{path}")
        } else {
            path.to_owned()
        }
    }

    fn current_token(&self) -> Option<String> {
        self.token
            .read()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .clone()
    }

    fn set_token(&self, token: Option<String>) {
        *self
            .token
            .write()
            .unwrap_or_else(std::sync::PoisonError::into_inner) = token;
    }

    fn http(&self) -> &Client {
        self.http.get_or_init(new_client)
    }

    async fn send<T: DeserializeOwned>(&self, request: RequestBuilder) -> Result<T, ApiError> {
        let request = match self.current_token() {
            Some(token) => request.bearer_auth(token),
            None => request,
        };
        let answer = request.send().await?;
        match answer.status() {
            StatusCode::UNAUTHORIZED => Err(ApiError::SignedOut),
            status if status.is_success() => Ok(answer.json().await?),
            status => {
                tracing::warn!(%status, path = answer.url().path(), "the server refused a request");
                Err(ApiError::Server)
            }
        }
    }

    async fn get<T: DeserializeOwned>(
        &self,
        path: &str,
        query: &[(&str, String)],
    ) -> Result<T, ApiError> {
        self.send(self.http().get(format!("{BASE}{path}")).query(query))
            .await
    }

    /// Signs in and saves the session.
    ///
    /// # Errors
    /// Wrong credentials, an account with an authenticator, or an unreachable server.
    pub async fn sign_in(&self, username: &str, password: &str) -> Result<(), ApiError> {
        self.set_token(None);
        let form = [("username", username), ("password", password)];
        let answer = self
            .http()
            .post(format!("{BASE}/auth/login"))
            .form(&form)
            .send()
            .await?;
        let status = answer.status();
        let body = answer.text().await?;
        if !status.is_success() {
            let needs_code =
                body.contains("code_required") || body.contains("authenticator_required");
            return Err(match status {
                _ if needs_code => ApiError::NeedsCode,
                StatusCode::UNAUTHORIZED => ApiError::SignedOut,
                _ => ApiError::Server,
            });
        }
        let token: Token = serde_json::from_str(&body).map_err(|_| ApiError::Server)?;
        if let Err(error) = token::save(&token.access_token) {
            tracing::warn!(%error, "the session won't survive a restart");
        }
        self.set_token(Some(token.access_token));
        Ok(())
    }

    /// Forgets the session, here and on disk.
    pub fn sign_out(&self) {
        token::forget();
        self.set_token(None);
    }

    /// The signed-in reader.
    ///
    /// # Errors
    /// See [`ApiError`].
    pub async fn me(&self) -> Result<User, ApiError> {
        self.get("/auth/me", &[]).await
    }

    /// How many notifications are unread.
    ///
    /// # Errors
    /// See [`ApiError`].
    pub async fn unread(&self) -> Result<u32, ApiError> {
        self.get::<Unread>("/notifications/unread_count", &[])
            .await
            .map(|u| u.count)
    }

    /// [`PAGE`] entries of the library from `offset`.
    ///
    /// # Errors
    /// See [`ApiError`].
    pub async fn library(
        &self,
        filter: &LibraryFilter,
        offset: usize,
    ) -> Result<Vec<Entry>, ApiError> {
        let mut query = vec![
            ("limit", PAGE.to_string()),
            ("offset", offset.to_string()),
            ("lang", "en".to_owned()),
        ];
        query.extend(
            filter
                .kind
                .map(|kind| ("media_type", kind.wire().to_owned())),
        );
        query.extend(
            filter
                .status
                .map(|status| ("status_filter", status.wire().to_owned())),
        );
        query.extend(
            filter
                .favorites
                .then(|| ("favorites_only", "true".to_owned())),
        );
        let search = filter.search.trim();
        query.extend((!search.is_empty()).then(|| ("search", search.to_owned())));
        self.get("/media", &query).await
    }

    /// One library entry, fresh.
    ///
    /// # Errors
    /// See [`ApiError`].
    pub async fn entry(&self, id: i64) -> Result<Entry, ApiError> {
        self.get(&format!("/media/{id}"), &[]).await
    }

    /// What the catalog knows of a title.
    ///
    /// # Errors
    /// See [`ApiError`].
    pub async fn details(&self, title: i64) -> Result<Details, ApiError> {
        self.get(
            &format!("/catalog/{title}"),
            &[("language", "en".to_owned())],
        )
        .await
    }

    /// A title's cast and directors.
    ///
    /// # Errors
    /// See [`ApiError`].
    pub async fn credits(&self, title: i64) -> Result<Credits, ApiError> {
        self.get(&format!("/catalog/{title}/credits"), &[]).await
    }

    /// A season's episodes.
    ///
    /// # Errors
    /// See [`ApiError`].
    pub async fn season(&self, title: i64, season: u32) -> Result<Vec<Episode>, ApiError> {
        self.get(
            &format!("/catalog/{title}/seasons/{season}"),
            &[("language", "en".to_owned())],
        )
        .await
    }

    /// The episodes of an entry the reader has watched.
    ///
    /// # Errors
    /// See [`ApiError`].
    pub async fn watched(&self, entry: i64) -> Result<Watched, ApiError> {
        self.get(&format!("/media/{entry}/episodes"), &[]).await
    }

    /// What Renar's readers give a title.
    ///
    /// # Errors
    /// See [`ApiError`].
    pub async fn ratings(&self, kind: Kind, title: i64) -> Result<Ratings, ApiError> {
        self.get(
            "/media/ratings",
            &[
                ("media_type", kind.wire().to_owned()),
                ("title_id", title.to_string()),
            ],
        )
        .await
    }

    /// A title's newest comments.
    ///
    /// # Errors
    /// See [`ApiError`].
    pub async fn comments(&self, kind: Kind, title: i64) -> Result<Vec<Comment>, ApiError> {
        let query = [
            ("media_type", kind.wire().to_owned()),
            ("title_id", title.to_string()),
            ("sort", "desc".to_owned()),
            ("limit", COMMENTS.to_string()),
            ("offset", "0".to_owned()),
        ];
        self.get("/comments", &query).await
    }
}
