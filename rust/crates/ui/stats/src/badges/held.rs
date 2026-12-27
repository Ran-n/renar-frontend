/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 14:58:09.256862
+ Revised: 	2026/12/27 14:58:09.256862
*/

//! Loading somebody's badges. The server decides who may see them.

use dioxus::prelude::*;
use renar_model_api::Badge;
use renar_platform_api::{Api, ApiError};
use renar_ui_auth::ended;

use super::kinds::best_first;
use super::words::{grouped, public};

#[derive(Debug, Clone, PartialEq)]
pub enum Held {
    Loading,
    /// No such profile for this reader, or a suspended one, which its screen says by itself.
    Gone,
    Failed(ApiError),
    /// Each badge with its tiers, the best first.
    Ready(Vec<Vec<Badge>>),
}

/// The badges of the reader `user`, or the signed-in reader's own.
async fn load(user: Option<i64>) -> Result<Vec<Badge>, ApiError> {
    let api = consume_context::<Api>();
    if let Some(user) = user {
        return api.badges_of(user).await.map(|shelf| shelf.badges);
    }
    let own = api.my_badges().await?;
    Ok(own.badges.into_iter().map(public).collect())
}

/// Loads them into `held`. Those already there stay until the new ones come, and when they don't.
pub fn fill_in(mut held: Signal<Held>, user: Option<i64>) {
    if !matches!(*held.peek(), Held::Ready(_)) {
        held.set(Held::Loading);
    }
    spawn(async move {
        let new = match load(user).await {
            Ok(badges) => Held::Ready(best_first(grouped(badges))),
            Err(ApiError::Refused {
                status: 404 | 410, ..
            }) => Held::Gone,
            Err(ApiError::SessionOver) => return,
            Err(error) if ended(&error) => return,
            Err(error) => {
                tracing::warn!(%error, "the badges didn't load");
                if matches!(*held.peek(), Held::Ready(_)) {
                    return;
                }
                Held::Failed(error)
            }
        };
        if *held.peek() != new {
            held.set(new);
        }
    });
}
