/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:43.326326
+ Revised: 	2026/12/28 06:59:48.640096
*/

//! Writes that end even when the reader leaves the screen that asked for them.

use renar_platform_api::ApiError;
use renar_ui_shared::outlive;

/// Runs `write` as [`outlive`] does and answers what it answered; the app closing counts as the session's end.
///
/// # Errors
/// What `write` failed with.
pub async fn see_through<T: 'static>(
    write: impl Future<Output = Result<T, ApiError>> + 'static,
) -> Result<T, ApiError> {
    outlive(write).await.unwrap_or(Err(ApiError::SessionOver))
}
