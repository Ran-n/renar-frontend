/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:32.326771
+ Revised: 	2026/12/25 02:50:32.326771
*/

//! Reading and saving the account, and telling the whole app.

use dioxus::prelude::*;
use renar_model_api::{ProfileUpdate, User};
use renar_platform_api::{Api, ApiError};
use renar_ui_auth::remember_saved;
use renar_ui_shared::{Change, Changes};

/// Asks the server who the reader is now, and tells the whole app.
///
/// # Errors
/// [`ApiError`] when the server can't say; what was known stays.
pub async fn refresh() -> Result<(), ApiError> {
    let (_, other_language) = renar_ui_auth::refresh(&consume_context::<Api>()).await?;
    if other_language {
        consume_context::<Changes>().note(Change::Everything); // titles are in the reader's language
    }
    Ok(())
}

/// Saves the profile's fields that are set, and tells the whole app what the server kept.
///
/// # Errors
/// [`ApiError`] when it wasn't saved.
pub async fn save(change: &ProfileUpdate) -> Result<User, ApiError> {
    let user = consume_context::<Api>().update_profile(change).await?;
    remember_saved(user.clone());
    Ok(user)
}
