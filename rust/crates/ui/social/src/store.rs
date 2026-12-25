/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:35.660200
+ Revised: 	2026/12/25 02:50:35.660200
*/

//! What outlives the screens about people.

use std::collections::HashMap;

use dioxus::prelude::*;
use renar_ui_shared::{Account, Screen};
use renar_ui_stats::List;

use crate::sources::Feed;

/// The feed and the people met so far, shared through the context.
#[derive(Clone, Copy, PartialEq)]
pub struct Social {
    /// The feed as last loaded.
    pub(crate) feed: List<Feed>,
    /// Whose feed it is.
    owner: Signal<Option<i64>>,
    /// The ids of the people met, by username in lower case: a screen names a person, and the server wants the id.
    met: Signal<HashMap<String, i64>>,
}

impl Social {
    /// Nothing yet. Call it inside a component.
    #[must_use]
    pub fn new() -> Self {
        Self {
            feed: List::new(Feed),
            owner: Signal::new(None),
            met: Signal::new(HashMap::new()),
        }
    }

    /// Drops what belongs to another account than the one signed in, and all of the feed but its first page.
    pub(crate) fn open(mut self) {
        let user = consume_context::<Account>().now().map(|user| user.id);
        if *self.owner.peek() == user {
            self.feed.fold();
            return;
        }
        self.owner.set(user);
        self.met.write().clear();
        self.feed.forget();
    }

    /// The page of the person called `username`, whose id is remembered for it.
    #[must_use]
    pub fn page_of(mut self, user: i64, username: &str) -> Screen {
        self.met.write().insert(username.to_lowercase(), user);
        Screen::User(username.to_owned())
    }

    /// The id of the person called `username`, when they were met.
    pub(crate) fn id_of(self, username: &str) -> Option<i64> {
        self.met.peek().get(&username.to_lowercase()).copied()
    }
}

impl Default for Social {
    fn default() -> Self {
        Self::new()
    }
}
