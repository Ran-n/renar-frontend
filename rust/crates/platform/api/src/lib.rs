/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:13.080538
+ Revised: 	2026/12/24 09:41:13.080538
*/

//! The server: one pooled client, the requests the three screens make, and the saved session.
//!
//! The address is baked in from `RENAR_API_URL` when building; without it a build talks to the bench server on this
//! machine, never to the real one.

mod client;
mod error;
mod token;

pub use client::{Api, LibraryFilter, PAGE};
pub use error::ApiError;
