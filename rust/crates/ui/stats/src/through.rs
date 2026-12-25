/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:43.326326
+ Revised: 	2026/12/25 02:50:43.326326
*/

//! Writes that end even when the reader leaves the screen that asked for them.

use dioxus::core::spawn_forever;
use futures_channel::oneshot;
use renar_platform_api::ApiError;

/// Runs `write` to its end, whatever happens to the screen, and answers what it answered. `write` runs outside every
/// screen, so it can't read a context: take what it needs before.
///
/// # Errors
/// What `write` failed with.
pub async fn see_through<T: 'static>(
    write: impl Future<Output = Result<T, ApiError>> + 'static,
) -> Result<T, ApiError> {
    let (answered, answer) = oneshot::channel();
    spawn_forever(async move {
        drop(answered.send(write.await)); // nobody waits any more when the screen is gone
    });
    answer.await.unwrap_or(Err(ApiError::SessionOver))
}
