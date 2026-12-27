/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:42:17.369653
+ Revised: 	2026/12/27 23:00:17.550849
*/

//! The pictures the app has shown, kept on the device: a poster is fetched once, and is there at the next start and
//! without a connection. A web view's own cache holds too few for a long library.
//!
//! The page's requests must be answered at once: Android's web view waits for one answer before it asks for the next,
//! and the reader's taps go the same way. So a picture that isn't kept is answered with "not yet" ([`Pictures::kept`]),
//! fetched beside the others ([`Pictures::fetch`]), and asked for again. One that couldn't be had is remembered until it
//! is worth another try ([`Pictures::take_failed`]).

mod folder;

use std::collections::{HashMap, HashSet};
use std::path::PathBuf;
use std::sync::atomic::{AtomicU32, Ordering};
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};

use folder::Folder;
use renar_platform_api::Api;
use tokio::sync::Semaphore;

/// About 5,000 posters.
const LIMIT: u64 = 200 * 1024 * 1024;
/// How many new pictures are kept between two looks at the limit.
const LOOK_EVERY: u32 = 200;
/// Fetches at a time.
const AT_ONCE: usize = 8;

/// The server's pictures. Cheap to clone.
#[derive(Clone)]
pub struct Pictures(Arc<Inner>);

struct Inner {
    api: Api,
    folder: Option<Folder>,
    saved: AtomicU32,
    turns: Semaphore,
    waiting: Mutex<Waiting>,
}

#[derive(Default)]
struct Waiting {
    /// Being fetched now.
    fetching: HashSet<String>,
    /// They couldn't be had, and another time they may.
    failed: HashSet<String>,
    /// Fetched, but the device has no room: handed out once from here.
    unsaved: HashMap<String, Picture>,
}

/// A picture.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Picture {
    /// The file.
    pub bytes: Vec<u8>,
    /// Its MIME type.
    pub kind: &'static str,
}

impl Picture {
    fn new(bytes: Vec<u8>) -> Option<Self> {
        let kind = kind_of(&bytes)?;
        Some(Self { bytes, kind })
    }
}

impl Pictures {
    /// Pictures of `api`'s server, kept in `folder` when there is one.
    #[must_use]
    pub fn new(api: Api, folder: Option<PathBuf>) -> Self {
        let pictures = Self(Arc::new(Inner {
            api,
            folder: folder.map(|folder| Folder::new(folder.join("pictures"))),
            saved: AtomicU32::new(0),
            turns: Semaphore::new(AT_ONCE),
            waiting: Mutex::default(),
        }));
        pictures.prune_soon();
        pictures
    }

    /// The picture at `path`, the server's own path with its query, or `None` when it has to be fetched.
    #[must_use]
    pub fn kept(&self, path: &str) -> Option<Picture> {
        if let Some(picture) = self.waiting().unsaved.remove(path) {
            return Some(picture);
        }
        Picture::new(self.0.folder.as_ref()?.load(path)?)
    }

    /// Fetches the picture at `path`. True once [`Pictures::kept`] has it; false when it couldn't be had, and when
    /// another call is already fetching it.
    pub async fn fetch(&self, path: &str) -> bool {
        if !self.waiting().fetching.insert(path.to_owned()) {
            return false;
        }
        let picture = self.load(path).await;
        let came = picture.is_some();
        if let Some(picture) = picture {
            self.keep(path, picture);
        }
        let mut waiting = self.waiting();
        waiting.fetching.remove(path);
        if came {
            waiting.failed.remove(path);
        }
        came
    }

    /// The paths of the pictures that couldn't be had since the last call, for the page to ask for those it still shows.
    /// One the server said it doesn't have isn't among them.
    #[must_use]
    pub fn take_failed(&self) -> Vec<String> {
        self.waiting().failed.drain().collect()
    }

    async fn load(&self, path: &str) -> Option<Picture> {
        let _turn = self.0.turns.acquire().await.ok()?;
        match self.0.api.load_picture(path).await {
            Ok(bytes) => {
                if let Some(picture) = Picture::new(bytes) {
                    return Some(picture);
                }
                tracing::warn!("something else came in place of a picture"); // a Wi-Fi's sign-in page
            }
            Err(error) if error.is_missing() => return None,
            Err(_) => {} // logged already
        }
        self.waiting().failed.insert(path.to_owned());
        None
    }

    fn keep(&self, path: &str, picture: Picture) {
        let saved = self
            .0
            .folder
            .as_ref()
            .map(|folder| folder.save(path, &picture.bytes));
        if !matches!(saved, Some(Ok(()))) {
            tracing::warn!(?saved, "a picture couldn't be kept");
            self.waiting().unsaved.insert(path.to_owned(), picture);
            return;
        }
        let saved = self.0.saved.fetch_add(1, Ordering::Relaxed) + 1;
        if saved.is_multiple_of(LOOK_EVERY) {
            self.prune_soon();
        }
    }

    fn waiting(&self) -> MutexGuard<'_, Waiting> {
        self.0
            .waiting
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
    }

    fn prune_soon(&self) {
        let pictures = self.clone();
        std::thread::spawn(move || {
            if let Some(folder) = &pictures.0.folder {
                folder.prune(LIMIT);
            }
        });
    }
}

/// The MIME type a file's first bytes tell, or `None` for anything but a picture.
fn kind_of(bytes: &[u8]) -> Option<&'static str> {
    Some(match bytes {
        [0xff, 0xd8, 0xff, ..] => "image/jpeg",
        [0x89, b'P', b'N', b'G', ..] => "image/png",
        [
            b'R',
            b'I',
            b'F',
            b'F',
            _,
            _,
            _,
            _,
            b'W',
            b'E',
            b'B',
            b'P',
            ..,
        ] => "image/webp",
        [b'G', b'I', b'F', b'8', ..] => "image/gif",
        _ => return None,
    })
}

#[cfg(test)]
mod tests {
    use std::time::Duration;

    use renar_platform_api::Api;
    use wiremock::matchers::path;
    use wiremock::{Mock, MockServer, ResponseTemplate};

    use super::Pictures;

    const JPEG: &[u8] = &[0xff, 0xd8, 0xff, 0xe0, 1, 2, 3];
    const POSTER: &str = "/images/titles/7/poster?size=w342";

    async fn answering(answer: ResponseTemplate, times: u64) -> MockServer {
        let server = MockServer::start().await;
        Mock::given(path("/images/titles/7/poster"))
            .respond_with(answer)
            .expect(times)
            .mount(&server)
            .await;
        server
    }

    fn jpeg() -> ResponseTemplate {
        ResponseTemplate::new(200).set_body_raw(JPEG, "image/jpeg")
    }

    #[tokio::test]
    async fn a_picture_is_fetched_once_and_outlives_the_app() {
        let server = answering(jpeg(), 1).await;
        let folder = tempfile::tempdir().expect("a folder");
        let start = || Pictures::new(Api::at(&server.uri(), None), Some(folder.path().to_owned()));
        let pictures = start();
        assert_eq!(pictures.kept(POSTER), None);
        assert!(pictures.fetch(POSTER).await);
        for pictures in [pictures, start()] {
            let picture = pictures.kept(POSTER).expect("it was kept");
            assert_eq!((&*picture.bytes, picture.kind), (JPEG, "image/jpeg"));
        }
    }

    #[tokio::test]
    async fn two_places_that_show_a_picture_fetch_it_once() {
        let server = answering(jpeg().set_delay(Duration::from_millis(100)), 1).await;
        let folder = tempfile::tempdir().expect("a folder");
        let pictures = Pictures::new(Api::at(&server.uri(), None), Some(folder.path().to_owned()));
        let (first, second) = tokio::join!(pictures.fetch(POSTER), pictures.fetch(POSTER));
        assert_eq!((first, second), (true, false));
    }

    #[tokio::test]
    async fn a_page_in_place_of_a_picture_is_neither_shown_nor_kept() {
        let page = ResponseTemplate::new(200).set_body_raw("<html>", "text/html");
        let server = answering(page, 2).await;
        let folder = tempfile::tempdir().expect("a folder");
        let pictures = Pictures::new(Api::at(&server.uri(), None), Some(folder.path().to_owned()));
        for _ in 0..2 {
            assert!(!pictures.fetch(POSTER).await);
            assert_eq!(pictures.kept(POSTER), None);
        }
    }

    #[tokio::test]
    async fn what_could_not_be_had_is_asked_for_again_unless_the_server_has_none() {
        for (status, again) in [(500, true), (404, false)] {
            let server = answering(ResponseTemplate::new(status), 1).await;
            let pictures = Pictures::new(Api::at(&server.uri(), None), None);
            assert!(!pictures.fetch(POSTER).await);
            let failed = pictures.take_failed();
            assert_eq!(failed == [POSTER], again, "{status}");
            assert!(pictures.take_failed().is_empty(), "each failure once");
        }
    }

    #[tokio::test]
    async fn a_picture_that_came_later_is_no_failure() {
        let server = answering(ResponseTemplate::new(500), 1).await;
        let pictures = Pictures::new(Api::at(&server.uri(), None), None);
        assert!(!pictures.fetch(POSTER).await);
        server.reset().await;
        Mock::given(path("/images/titles/7/poster"))
            .respond_with(jpeg())
            .mount(&server)
            .await;
        assert!(pictures.fetch(POSTER).await);
        assert!(pictures.take_failed().is_empty());
    }

    #[tokio::test]
    async fn without_room_a_picture_is_still_shown() {
        let server = answering(jpeg(), 1).await;
        let pictures = Pictures::new(Api::at(&server.uri(), None), None);
        assert!(pictures.fetch(POSTER).await);
        assert!(pictures.kept(POSTER).is_some());
        assert_eq!(pictures.kept(POSTER), None);
    }
}
