/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:11.380910
+ Revised: 	2026/12/24 09:41:11.380910
*/

//! People: the reader, a title's cast, and who comments.

use serde::Deserialize;

/// The signed-in reader, from `GET /auth/me`.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct User {
    /// The account's id.
    pub id: i64,
    /// The account's name.
    pub username: String,
}

/// Someone in a title's credits.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct Person {
    /// The person's id.
    pub id: i64,
    /// Their name.
    pub name: String,
    /// Their photo's path on the server.
    pub profile_url: Option<String>,
    /// The role, or the job for the crew.
    #[serde(default)]
    pub character: String,
}

/// One comment under a title.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct Comment {
    /// The comment's id.
    pub id: i64,
    /// Who wrote it; None once the account is gone.
    pub username: Option<String>,
    /// What it says.
    pub text: String,
    /// When, as the server wrote it (ISO 8601).
    pub created_at: String,
    /// How many liked it.
    pub likes: u32,
    /// How many disliked it.
    pub dislikes: u32,
}
