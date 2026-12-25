/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:27.315630
+ Revised: 	2026/12/25 14:19:27.315630
*/

//! Where a copy learns of a newer release. A phone asks the server the reader chose ([`backend`]), as each of its
//! other requests does; a computer's copy asks the forges ([`forges`]). Neither ever asks the other's.

pub mod backend;
pub mod forge_json;
pub mod forges;

use crate::release::Offer;

/// A standing message for the version row, with nothing to download.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Notice {
    /// A newer release exists, over the size limit.
    ReleaseTooLarge,
    /// A newer release's download address isn't https.
    ReleaseNotHttps,
    /// The last check failed.
    CheckFailed,
    /// A newer release has no file for this system yet (a computer's copy).
    NoBuild,
    /// A newer release isn't signed with a release key (a computer's copy).
    Unsigned,
}

/// What a check that got an answer found.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Checked {
    /// The update to offer.
    pub offer: Option<Offer>,
    /// What to say when there is none to offer.
    pub notice: Option<Notice>,
    /// The newest version the feed named, when it is newer than this copy.
    pub newest: Option<String>,
}
