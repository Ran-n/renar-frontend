/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:35.445452
+ Revised: 	2026/12/25 02:50:35.445452
*/

//! Someone's profile as it is loaded.

use dioxus::prelude::*;
use renar_model_api::PublicUser;
use renar_platform_api::{Api, ApiError};
use renar_ui_auth::ended;
use renar_ui_shared::Account;
use renar_ui_stats::List;
use renar_ui_watch::complain;

use crate::Social;
use crate::sources::Saved;

/// The screen's state.
#[derive(Clone, Copy, PartialEq)]
pub struct Person {
    username: Signal<String>,
    id: Signal<Option<i64>>,
    /// Who they are; `None` until the server has said it.
    pub user: Signal<Option<PublicUser>>,
    /// Why it didn't.
    pub problem: Signal<Option<ApiError>>,
    /// What they saved.
    pub library: List<Saved>,
    suspended: Signal<bool>,
    /// Counts loads: the newest wins.
    turn: Signal<u64>,
}

/// Whether the account was suspended.
const fn is_gone(error: &ApiError) -> bool {
    matches!(error, ApiError::Refused { status: 410, .. })
}

/// The id of the person called exactly `username` among `found`.
fn id_in(found: &[PublicUser], username: &str) -> Option<i64> {
    let same = |user: &&PublicUser| user.username.to_lowercase() == username.to_lowercase();
    found.iter().find(same).map(|user| user.id)
}

fn nobody() -> ApiError {
    ApiError::Refused {
        status: 404,
        detail: "User not found".into(),
    }
}

impl Person {
    /// Nothing loaded yet. Call it inside a component.
    pub fn new(username: String) -> Self {
        let id = Signal::new(None);
        Self {
            username: Signal::new(username),
            id,
            user: Signal::new(None),
            problem: Signal::new(None),
            library: List::new(Saved(id)),
            suspended: Signal::new(false),
            turn: Signal::new(0),
        }
    }

    /// Whether any answer said that the account is suspended; the caller is redrawn when it changes.
    pub fn is_suspended(self) -> bool {
        let gone = |problem: Signal<Option<ApiError>>| problem.read().as_ref().is_some_and(is_gone);
        (self.suspended)() || gone(self.library.problem) || gone(self.library.stuck)
    }

    /// Shows the account as suspended.
    pub fn suspend(mut self) {
        self.suspended.set(true);
    }

    /// Loads the profile and the library. What is on screen stays until the new ones come.
    pub fn load(mut self) {
        let turn = *self.turn.peek() + 1;
        self.turn.set(turn);
        self.problem.set(None);
        spawn(async move {
            let answer = self.fetch().await;
            if *self.turn.peek() != turn {
                return;
            }
            match answer {
                Ok(user) => self.show(user),
                Err(error) if is_gone(&error) => self.suspend(),
                Err(error) => self.fail(error),
            }
        });
    }

    async fn fetch(mut self) -> Result<PublicUser, ApiError> {
        let id = self.find().await?;
        if *self.id.peek() != Some(id) {
            self.id.set(Some(id));
        }
        // the first time both load at once; later the profile goes first, to say whether there still is a library
        if self.user.peek().is_none() {
            self.library.refresh();
        }
        consume_context::<Api>().user(id).await
    }

    /// The person's id: the reader's own, one of somebody met, or what a search says. The search leaves the reader out.
    async fn find(self) -> Result<i64, ApiError> {
        if let Some(id) = *self.id.peek() {
            return Ok(id);
        }
        let username = self.username.peek().clone();
        let own = consume_context::<Account>().now();
        let own = own.filter(|user| user.username.to_lowercase() == username.to_lowercase());
        let known = own.map(|user| user.id);
        let met = || consume_context::<Social>().id_of(&username);
        if let Some(id) = known.or_else(met) {
            return Ok(id);
        }
        let found = consume_context::<Api>().search_users(&username).await?;
        id_in(&found, &username).ok_or_else(nobody)
    }

    fn show(mut self, user: PublicUser) {
        let is_first = self.user.peek().is_none();
        self.suspended.set(false);
        self.user.set(Some(user));
        if !is_first {
            self.library.refresh();
        }
    }

    /// A profile already on screen stays there, and the reader is told that it may be old.
    fn fail(mut self, error: ApiError) {
        if self.user.peek().is_some() {
            complain(&error, None);
        } else if error != ApiError::SessionOver && !ended(&error) {
            self.problem.set(Some(error));
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::PublicUser;

    use super::id_in;

    #[test]
    fn only_the_whole_name_is_the_person_in_any_case() {
        let person = |id, name: &str| PublicUser {
            id,
            username: name.into(),
            ..PublicUser::default()
        };
        let found = [person(1, "reader_two"), person(2, "Reader")];
        assert_eq!(id_in(&found, "reader"), Some(2));
        assert_eq!(id_in(&found, "read"), None);
    }
}
