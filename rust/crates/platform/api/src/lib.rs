/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:13.080538
+ Revised: 	2026/12/25 14:19:34.071276
*/

//! The server: one pooled client, every request the app makes, its live events, and the saved session.
//!
//! The address is baked in from `RENAR_API_URL` when building; without it a build talks to the bench server on this
//! machine, never to the real one. Each call answers with the server's own shapes (`renar-model-api`) or an
//! [`ApiError`].

#![allow(
    clippy::missing_errors_doc,
    reason = "every call fails as ApiError says, and only so"
)]

mod call;
mod calls;
mod client;
mod error;
mod events;
mod flights;
mod human;
mod picture;
mod session;
mod token;

pub use calls::*;
pub use client::Api;
pub use error::ApiError;
pub use events::Event;
pub use human::{HumanCheck, Look};
pub use picture::{PictureSize, sized};
pub use session::Challenge;
