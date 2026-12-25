/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 00:06:39.594354
+ Revised: 	2026/12/25 00:06:39.594354
*/

//! Notifications, and the server's own state.

use renar_model_api::{Notification, Root, UnreadCount};
use reqwest::Method;

use crate::{Api, ApiError, Page};

const NOTICES: usize = 50;

impl Api {
    /// Some of the reader's notifications, from `from`, the newest first.
    pub async fn notifications(&self, from: usize) -> Result<Page<Notification>, ApiError> {
        self.rows("/notifications", NOTICES, from).await
    }

    /// How many are unread.
    pub async fn unread(&self) -> Result<i32, ApiError> {
        let unread: UnreadCount = self.get("/notifications/unread_count").answer().await?;
        Ok(unread.count)
    }

    /// Notes that one was read.
    pub async fn read_notification(&self, notification: i64) -> Result<(), ApiError> {
        let path = format!("/notifications/{notification}/read");
        self.call(Method::POST, &path).done().await
    }

    /// Notes that all were read.
    pub async fn read_all_notifications(&self) -> Result<(), ApiError> {
        let call = self.call(Method::POST, "/notifications/read_all");
        call.done().await
    }

    /// Deletes one.
    pub async fn delete_notification(&self, notification: i64) -> Result<(), ApiError> {
        let path = format!("/notifications/{notification}");
        self.call(Method::DELETE, &path).done().await
    }

    /// Deletes all of them.
    pub async fn delete_all_notifications(&self) -> Result<(), ApiError> {
        self.call(Method::DELETE, "/notifications").done().await
    }

    /// The server's version and whether it is up.
    pub async fn server(&self) -> Result<Root, ApiError> {
        self.get("/").answer().await
    }
}
