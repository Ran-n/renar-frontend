/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.738935
+ Revised: 	2026/12/25 02:50:45.738935
*/

//! The colours premium offers, and the account they are for.

use dioxus::prelude::*;
use futures_util::future::{OptionFuture, join};
use renar_model_api::User;
use renar_platform_api::{Api, ApiError};
use renar_ui_auth::ended;
use renar_ui_profile::refresh;
use renar_ui_shared::Account;

/// What a screen of colours can show now.
#[derive(Debug, Clone, PartialEq)]
pub enum Ready {
    /// Nothing yet.
    Waiting,
    /// Why not.
    Failed(ApiError),
    /// The account, and the colours; none are offered without premium.
    Open(Box<User>, Vec<String>),
}

/// The colours, being loaded or loaded.
#[derive(Clone, Copy, PartialEq)]
pub struct Palette {
    colours: Signal<Option<Vec<String>>>,
    problem: Signal<Option<ApiError>>,
    account: Account,
}

/// Loads the colours when the screen is made, and the account again with them.
#[must_use]
pub fn use_palette() -> Palette {
    let palette = Palette {
        colours: use_signal(|| None),
        problem: use_signal(|| None),
        account: use_context::<Account>(),
    };
    use_hook(|| palette.load());
    palette
}

/// The colours, for a reader who may use them.
async fn offered(api: &Api, account: Account) -> Option<Result<Vec<String>, ApiError>> {
    let premium = account.now().is_some_and(|user| user.is_premium);
    OptionFuture::from(premium.then(|| api.premium_palette())).await
}

impl Palette {
    /// Loads both again.
    pub fn load(mut self) {
        self.problem.set(None);
        spawn(async move {
            let api = consume_context::<Api>();
            let (account, colours) = join(refresh(), offered(&api, self.account)).await;
            // who has premium may only be known by now
            let colours = match colours {
                None => offered(&api, self.account).await,
                known => known,
            };
            match (account, colours) {
                (Err(error), _) | (_, Some(Err(error))) if ended(&error) => {}
                (_, Some(Ok(colours))) => self.colours.set(Some(colours)),
                (_, Some(Err(error))) => self.problem.set(Some(error)),
                (Err(error), None) if self.account.now().is_none() => {
                    self.problem.set(Some(error));
                }
                (Err(error), None) => tracing::warn!(%error, "the account couldn't be read again"),
                (Ok(()), None) => {}
            }
        });
    }

    /// What can be shown; the caller is redrawn when it changes.
    #[must_use]
    pub fn ready(self) -> Ready {
        let problem = self.problem.read().clone();
        let colours = self.colours.read().clone();
        match (self.account.user(), colours, problem) {
            (Some(user), _, _) if !user.is_premium => Ready::Open(Box::new(user), Vec::new()),
            (Some(user), Some(colours), _) => Ready::Open(Box::new(user), colours),
            (_, _, Some(problem)) => Ready::Failed(problem),
            _ => Ready::Waiting,
        }
    }
}
