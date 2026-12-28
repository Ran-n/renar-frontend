/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:35.616765
+ Revised: 	2026/12/28 06:59:48.320995
*/

//! Where the lists of people, news and titles are read from.

use dioxus::prelude::*;
use renar_model_api::{Entry, FeedEntry, Notification, PublicUser};
use renar_platform_api::{Api, ApiError, Page};
use renar_ui_shared::{Account, Words};
use renar_ui_stats::Source;

/// What the people the reader follows did last.
#[derive(Clone, Copy, PartialEq)]
pub struct Feed;

impl Source for Feed {
    type Row = FeedEntry;
    const SIZE: usize = 50;

    async fn page(self, from: usize) -> Result<Page<FeedEntry>, ApiError> {
        let lang = consume_context::<Words>().lang();
        consume_context::<Api>().feed(lang, from).await
    }

    fn id(row: &FeedEntry) -> Option<i64> {
        Some(row.item_id)
    }
}

/// The people the reader follows.
#[derive(Clone, Copy, PartialEq)]
pub struct Following;

impl Source for Following {
    type Row = PublicUser;
    const SIZE: usize = 60;

    async fn page(self, from: usize) -> Result<Page<PublicUser>, ApiError> {
        let user = consume_context::<Account>().now();
        let user = user.ok_or(ApiError::SessionOver)?;
        consume_context::<Api>().following(user.id, from).await
    }

    fn id(row: &PublicUser) -> Option<i64> {
        Some(row.id)
    }
}

/// The people the reader blocked.
#[derive(Clone, Copy, PartialEq)]
pub struct Blocked;

impl Source for Blocked {
    type Row = PublicUser;
    const SIZE: usize = 60;

    async fn page(self, from: usize) -> Result<Page<PublicUser>, ApiError> {
        consume_context::<Api>().blocked(from).await
    }

    fn id(row: &PublicUser) -> Option<i64> {
        Some(row.id)
    }
}

/// The reader's notifications, the newest first.
#[derive(Clone, Copy, PartialEq)]
pub struct Notices;

impl Source for Notices {
    type Row = Notification;
    const SIZE: usize = 50;

    async fn page(self, from: usize) -> Result<Page<Notification>, ApiError> {
        consume_context::<Api>().notifications(from).await
    }

    fn id(row: &Notification) -> Option<i64> {
        Some(row.id)
    }
}

/// What someone saved. Their id comes later than the list: a screen only knows the name at first.
#[derive(Clone, Copy, PartialEq)]
pub struct Saved(pub Signal<Option<i64>>);

impl Source for Saved {
    type Row = Entry;
    const SIZE: usize = 100;

    async fn page(self, from: usize) -> Result<Page<Entry>, ApiError> {
        let user = self.0.peek().ok_or(ApiError::Malformed)?;
        let lang = consume_context::<Words>().lang();
        let api = consume_context::<Api>();
        api.user_library(user, lang, from).await
    }

    fn id(row: &Entry) -> Option<i64> {
        Some(row.id)
    }
}
