/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:34.944030
+ Revised: 	2026/12/28 05:51:21.919115
*/

//! What can be done with the notifications.

use dioxus::core::{ScopeId, Task, current_scope_id};
use dioxus::prelude::*;
use renar_model_api::{Entry, Notification};
use renar_platform_api::Api;
use renar_ui_shared::{Nav, Opening, Screen, spawn_in};
use renar_ui_stats::{List, see_through};
use renar_ui_watch::complain;

use crate::link;
use crate::sources::Notices;

/// The kind of one about a badge.
pub const BADGE_EARNED: &str = "badge_earned";

/// The page of the title a notification is about.
fn title_of(entry: Entry) -> Screen {
    let poster = entry.custom_poster_url.clone();
    Screen::Title(Box::new(Opening {
        kind: entry.media_type,
        title_id: entry.title_id,
        name: entry.display_title.clone(),
        poster: poster.or_else(|| entry.poster_url.clone()),
        entry: Some(Box::new(entry)),
        isbn: None,
    }))
}

/// The screen's state.
#[derive(Clone, Copy, PartialEq)]
pub struct Board {
    /// The notifications.
    pub list: List<Notices>,
    /// Whether one is being deleted, or all: one at a time.
    pub deleting: Signal<bool>,
    /// Whether the reader is asked about deleting them all.
    pub asking: Signal<bool>,
    /// The one being opened, by its id.
    pub opening: Signal<Option<i64>>,
    /// What opens it.
    going: CopyValue<Option<Task>>,
    /// The screen: a notification that goes from the list ends its row's own tasks.
    scope: ScopeId,
}

impl Board {
    /// Over `list`. Call it inside a component.
    pub fn new(list: List<Notices>) -> Self {
        Self {
            list,
            deleting: Signal::new(false),
            asking: Signal::new(false),
            opening: Signal::new(None),
            going: CopyValue::new(None),
            scope: current_scope_id(),
        }
    }

    /// Marks as read the notifications that `is_it` picks, on screen.
    fn mark(self, is_it: impl Fn(&Notification) -> bool) {
        self.list.edit(|notices| {
            let picked = notices.iter_mut().filter(|notice| is_it(notice));
            picked.for_each(|notice| notice.read = true);
        });
    }

    /// Marks one as read.
    pub fn read(self, id: i64) {
        let api = consume_context::<Api>();
        spawn_in(self.scope, async move {
            match see_through(async move { api.read_notification(id).await }).await {
                Ok(()) => self.mark(|notice| notice.id == id),
                Err(error) => complain(&error, None),
            }
        });
    }

    /// Marks all as read.
    pub fn read_all(self) {
        let api = consume_context::<Api>();
        spawn_in(self.scope, async move {
            match see_through(async move { api.read_all_notifications().await }).await {
                Ok(()) => {
                    self.mark(|_| true);
                    self.list.refresh(); // one may have come meanwhile
                }
                Err(error) => complain(&error, None),
            }
        });
    }

    /// Deletes the notification with this id, or every one.
    pub fn delete(mut self, id: Option<i64>) {
        if *self.deleting.peek() {
            return;
        }
        self.deleting.set(true);
        let api = consume_context::<Api>();
        let call = async move {
            match id {
                Some(id) => api.delete_notification(id).await,
                None => api.delete_all_notifications().await,
            }
        };
        spawn_in(self.scope, async move {
            let answer = see_through(call).await;
            self.deleting.set(false);
            match (answer, id) {
                (Ok(()), Some(id)) => self.list.remove(id),
                (Ok(()), None) => self.list.clear(),
                (Err(error), _) => complain(&error, None),
            }
        });
    }

    /// Goes to what `notice` is about, and marks it as read beside that. The one pressed last is the one that opens.
    pub fn open(mut self, notice: Notification) {
        if *self.opening.peek() == Some(notice.id) {
            return;
        }
        if let Some(older) = self.going.take() {
            older.cancel();
        }
        self.opening.set(Some(notice.id));
        if !notice.read {
            let api = consume_context::<Api>();
            spawn_in(self.scope, self.read_quietly(api, notice.id));
        }
        let going = spawn_in(self.scope, async move {
            self.go_to(&notice).await;
            self.opening.set(None);
            self.going.set(None);
        });
        self.going.set(Some(going));
    }

    /// Tells the server that the notification `id` was read. When that fails it stays unread, and only the log hears.
    async fn read_quietly(self, api: Api, id: i64) {
        match see_through(async move { api.read_notification(id).await }).await {
            Ok(()) => self.mark(|other| other.id == id),
            Err(error) => tracing::warn!(%error, "a notification stays unread"),
        }
    }

    async fn go_to(self, notice: &Notification) {
        let nav = consume_context::<Nav>();
        if let Some(entry) = notice.media_item_id {
            match consume_context::<Api>().entry(entry).await {
                Ok(entry) if nav.is_open(&Screen::Notifications) => nav.go(title_of(entry)),
                Ok(_) => {} // the reader went elsewhere meanwhile
                Err(error) => complain(&error, None),
            }
            return;
        }
        if notice.kind == BADGE_EARNED {
            nav.go(Screen::Profile); // its shelf has the badge
            return;
        }
        if let Some(address) = link::first_link(&notice.body) {
            link::open(address);
        }
        self.list.refresh();
    }
}

#[cfg(test)]
mod tests;
