/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 00:06:40.007334
+ Revised: 	2026/12/25 02:50:49.578678
*/

//! What readers write: comments and reviews, and what others make of them.

use renar_model_api::{Comment, CommentCreate, Kind, Review};
use reqwest::Method;
use serde_json::json;

use crate::call::Call;
use crate::{Api, ApiError, Page};

const COMMENTS: usize = 100;

/// A title, by its id or, when the catalog doesn't know it, by its name.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TitleRef {
    /// What it is.
    pub kind: Kind,
    /// Its id in the catalog.
    pub id: Option<i64>,
    /// Its name.
    pub name: String,
}

impl TitleRef {
    /// Adds to `call` which title is meant.
    pub(crate) fn ask<'a>(&self, call: Call<'a>) -> Call<'a> {
        let call = call.with("media_type", self.kind.wire());
        match self.id {
            Some(id) => call.with("title_id", id),
            None => call.with("title", &self.name),
        }
    }
}

/// A discussion: a title's, or one of its episodes'.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Thread {
    /// The title.
    pub title: TitleRef,
    /// The season and episode, for an episode's.
    pub episode: Option<(i32, i32)>,
}

/// Which comments of a discussion come first.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Hash)]
pub enum Order {
    /// The last one written.
    #[default]
    NewestFirst,
    /// The first one written.
    OldestFirst,
}

impl Order {
    /// The server's word for it.
    #[must_use]
    pub const fn wire(self) -> &'static str {
        match self {
            Self::NewestFirst => "desc",
            Self::OldestFirst => "asc",
        }
    }
}

/// Something a reader wrote, by its id, or the reader.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum Post {
    /// A comment.
    Comment(i64),
    /// A review.
    Review(i64),
    /// A reader's profile, which can only be reported.
    Profile(i64),
}

/// What the reader makes of something written.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum Mark {
    /// They like it.
    Like,
    /// They don't.
    Dislike,
    /// It breaks the rules.
    Report,
}

impl Post {
    fn mark(self, mark: Mark) -> String {
        let place = match self {
            Self::Comment(id) => format!("/comments/{id}"),
            Self::Review(id) => format!("/media/reviews/{id}"),
            Self::Profile(id) => format!("/users/{id}"),
        };
        let mark = match mark {
            Mark::Like => "like",
            Mark::Dislike => "dislike",
            Mark::Report => "report",
        };
        format!("{place}/{mark}")
    }
}

impl Api {
    /// Marks something written.
    pub async fn mark(&self, post: Post, mark: Mark) -> Result<(), ApiError> {
        self.call(Method::POST, &post.mark(mark)).done().await
    }

    /// Takes a mark back.
    pub async fn unmark(&self, post: Post, mark: Mark) -> Result<(), ApiError> {
        self.call(Method::DELETE, &post.mark(mark)).done().await
    }

    /// Some of a discussion from `from`, the newest first, each with its replies.
    pub async fn comments(&self, thread: &Thread, from: usize) -> Result<Page<Comment>, ApiError> {
        self.comments_by(thread, Order::NewestFirst, from).await
    }

    /// Some of a discussion from `from`, in `order`, each with its replies.
    pub async fn comments_by(
        &self,
        thread: &Thread,
        order: Order,
        from: usize,
    ) -> Result<Page<Comment>, ApiError> {
        let (season, episode) = thread.episode.unzip();
        let call = thread.title.ask(self.get("/comments"));
        let call = call.with("sort", order.wire());
        let call = call.maybe("season", season).maybe("episode", episode);
        let rows: Vec<_> = call.page(COMMENTS, from).answer().await?;
        let more = rows.len() == COMMENTS;
        Ok(Page { rows, more })
    }

    /// Says something in a discussion, or answers the comment `reply_to`.
    pub async fn post_comment(
        &self,
        thread: &Thread,
        text: &str,
        reply_to: Option<i64>,
    ) -> Result<Comment, ApiError> {
        let TitleRef { kind, id, name } = &thread.title;
        let (season, episode) = thread.episode.unzip();
        let body = CommentCreate {
            media_type: *kind,
            title_id: *id,
            title: id.is_none().then(|| name.clone()),
            season,
            episode,
            parent_id: reply_to,
            text: text.to_owned(),
        };
        let call = self.call(Method::POST, "/comments");
        call.json(&body).answer().await
    }

    /// Takes the reader's comment back.
    pub async fn delete_comment(&self, comment: i64) -> Result<(), ApiError> {
        let call = self.call(Method::DELETE, &format!("/comments/{comment}"));
        call.done().await
    }

    /// The reviews of a title.
    pub async fn reviews(&self, title: &TitleRef) -> Result<Vec<Review>, ApiError> {
        title.ask(self.get("/media/reviews")).answer().await
    }

    /// Reviews a title, with a rating of 1 to 100.
    pub async fn post_review(
        &self,
        title: &TitleRef,
        text: &str,
        rating: i32,
    ) -> Result<Review, ApiError> {
        let call = title.ask(self.call(Method::POST, "/media/reviews"));
        let call = call.json(&json!({ "text": text, "rating": rating }));
        call.answer().await
    }

    /// Rewrites the reader's review.
    pub async fn edit_review(
        &self,
        review: i64,
        text: &str,
        rating: i32,
    ) -> Result<Review, ApiError> {
        let call = self.call(Method::PATCH, &format!("/media/reviews/{review}"));
        let call = call.json(&json!({ "text": text, "rating": rating }));
        call.answer().await
    }

    /// Takes the reader's review back.
    pub async fn delete_review(&self, review: i64) -> Result<(), ApiError> {
        let call = self.call(Method::DELETE, &format!("/media/reviews/{review}"));
        call.done().await
    }
}
