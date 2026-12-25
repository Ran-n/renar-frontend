/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.731716
+ Revised: 	2026/12/25 10:20:10.878939
*/

//! Writing to an entry of the library so that nothing is lost and every screen learns of it.

use dioxus::core::spawn_forever;
use dioxus::prelude::*;
use futures_channel::oneshot;
use renar_platform_api::{Api, ApiError};
use renar_ui_shared::{Change, Changes, Toasts, Words};

use crate::Here;

/// Runs `job` to its end even when the reader leaves the screen meanwhile. `None` when there is nobody left to answer.
/// The job runs outside every screen: it takes what it needs from the context before it starts.
pub async fn finish<T: 'static>(job: impl Future<Output = T> + 'static) -> Option<T> {
    let (answered, answer) = oneshot::channel();
    spawn_forever(async move { drop(answered.send(job.await)) });
    answer.await.ok()
}

/// Runs `write` on the entry `entry` and answers what the server said. The write ends even when the reader leaves the
/// screen meanwhile, and every other screen is then told how the entry is now.
///
/// # Errors
/// What `write` failed with.
pub async fn change<T, F>(entry: i64, write: impl FnOnce(Api) -> F) -> Result<T, ApiError>
where
    T: 'static,
    F: Future<Output = Result<T, ApiError>> + 'static,
{
    let (api, changes) = (consume_context::<Api>(), consume_context::<Changes>());
    let writing = write(api.clone());
    let (answered, answer) = oneshot::channel();
    spawn_forever(async move {
        let done = writing.await;
        let saved = done.is_ok();
        drop(answered.send(done)); // nobody waits any more when the screen is gone
        if saved {
            tell(&api, changes, entry).await;
        }
    });
    answer.await.unwrap_or(Err(ApiError::SessionOver))
}

/// A write answers a summary, and the other screens show the entry whole: it is read again for them.
async fn tell(api: &Api, changes: Changes, entry: i64) {
    match api.entry(entry).await {
        Ok(entry) => changes.note(Change::Entry(Box::new(entry))),
        Err(error) => {
            tracing::warn!(%error, "the changed entry couldn't be read for the other screens");
        }
    }
}

/// Says why something failed, unless the session ended, which leads to signing in, or the reader has left the screen.
/// `instead` stands in for the server's own words.
pub fn complain(error: &ApiError, instead: Option<&'static str>) {
    let over = matches!(error, ApiError::SessionOver) || renar_ui_auth::ended(error);
    let left = try_consume_context::<Here>().is_some_and(|here| !here.is_open());
    if over || left {
        return;
    }
    let words = consume_context::<Words>();
    let text = match (error, instead) {
        (ApiError::Unreachable, _) | (_, None) => words.error(error),
        (_, Some(instead)) => instead.to_owned(),
    };
    consume_context::<Toasts>().complain(text);
}
