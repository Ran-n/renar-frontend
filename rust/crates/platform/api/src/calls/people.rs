/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 00:06:39.758710
+ Revised: 	2026/12/28 06:59:46.125789
*/

//! Other readers, and badges.

use jiff::civil::Date;
use renar_model_api::{
    BadgeShelf, Entry, FeedEntry, MyBadge, MyBadgeShelf, PublicUser, StreakHistory,
};
use renar_model_i18n::Lang;
use reqwest::Method;
use serde_json::json;

use crate::{Api, ApiError, Page};

const FEED: usize = 50;
const SHELF: usize = 100;
const PEOPLE: usize = 60;

impl Api {
    /// The readers whose name matches `text`.
    pub async fn search_users(&self, text: &str) -> Result<Vec<PublicUser>, ApiError> {
        self.get("/users/search").with("q", text).answer().await
    }

    /// A reader's profile.
    pub async fn user(&self, user: i64) -> Result<PublicUser, ApiError> {
        self.get(&format!("/users/{user}")).answer().await
    }

    /// Some of a reader's library, from `from`, its titles named in `lang`.
    pub async fn user_library(
        &self,
        user: i64,
        lang: Lang,
        from: usize,
    ) -> Result<Page<Entry>, ApiError> {
        self.titled_rows(&format!("/users/{user}/media"), lang, (SHELF, from))
            .await
    }

    /// Some of what the people the reader follows did, from `from`, the newest first, with the titles
    /// named in `lang`.
    pub async fn feed(&self, lang: Lang, from: usize) -> Result<Page<FeedEntry>, ApiError> {
        self.titled_rows("/feed", lang, (FEED, from)).await
    }

    /// Some of those a reader follows, from `from`.
    pub async fn following(&self, user: i64, from: usize) -> Result<Page<PublicUser>, ApiError> {
        self.rows(&format!("/users/{user}/following"), PEOPLE, from)
            .await
    }

    /// Some of those who follow a reader, from `from`.
    pub async fn followers(&self, user: i64, from: usize) -> Result<Page<PublicUser>, ApiError> {
        self.rows(&format!("/users/{user}/followers"), PEOPLE, from)
            .await
    }

    /// Some of those the reader blocked, from `from`, the newest first.
    pub async fn blocked(&self, from: usize) -> Result<Page<PublicUser>, ApiError> {
        self.rows("/users/blocked", PEOPLE, from).await
    }

    /// Follows a reader.
    pub async fn follow(&self, user: i64) -> Result<(), ApiError> {
        self.call(Method::POST, &follow(user)).done().await
    }

    /// Stops following a reader.
    pub async fn unfollow(&self, user: i64) -> Result<(), ApiError> {
        self.call(Method::DELETE, &follow(user)).done().await
    }

    /// Blocks a reader: neither sees the other any more, and neither follows the other.
    pub async fn block(&self, user: i64) -> Result<(), ApiError> {
        self.call(Method::POST, &block(user)).done().await
    }

    /// Lets a blocked reader back.
    pub async fn unblock(&self, user: i64) -> Result<(), ApiError> {
        self.call(Method::DELETE, &block(user)).done().await
    }

    /// The reader's own badges and streak.
    pub async fn my_badges(&self) -> Result<MyBadgeShelf, ApiError> {
        self.get("/badges/mine").answer().await
    }

    /// The days behind the reader's streak from `from` to `to`, at most 42, with days as their clock counts them
    /// (`offset`, minutes east of UTC). A server older than it answers 404.
    pub async fn streak_days(
        &self,
        (from, to): (Date, Date),
        offset: Option<i32>,
    ) -> Result<StreakHistory, ApiError> {
        let call = self.get("/badges/streak/days").with("from", from);
        let call = call.with("to", to).maybe("utc_offset", offset);
        call.answer().await
    }

    /// The badges whose card is still to be shown, in the order earned.
    pub async fn unseen_badges(&self) -> Result<Vec<MyBadge>, ApiError> {
        self.get("/badges/unseen").answer().await
    }

    /// Notes that the cards of `badges` were shown.
    pub async fn mark_badges_seen(&self, badges: &[i64]) -> Result<(), ApiError> {
        let call = self.call(Method::POST, "/badges/seen");
        call.json(&json!({ "ids": badges })).done().await
    }

    /// Another reader's badges and streak.
    pub async fn badges_of(&self, user: i64) -> Result<BadgeShelf, ApiError> {
        self.get(&format!("/users/{user}/badges")).answer().await
    }
}

fn follow(user: i64) -> String {
    format!("/users/{user}/follow")
}

fn block(user: i64) -> String {
    format!("/users/{user}/block")
}
