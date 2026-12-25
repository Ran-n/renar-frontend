/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.481676
+ Revised: 	2026/12/25 02:50:44.481676
*/

//! The last rating the reader gave on this device: their own comments on the same title carry it.

use dioxus::prelude::*;
use renar_platform_api::Thread;

use crate::identity::identity;

/// A rating and what it is of.
#[derive(Debug, Clone, PartialEq)]
pub struct Newest {
    of: String,
    /// `None` when it was taken away.
    pub rating: Option<i32>,
}

static NEWEST: GlobalSignal<Option<Newest>> = Signal::global(|| None);

/// Notes that the reader gave `of` this rating.
pub fn tell(of: &Thread, rating: Option<i32>) {
    let of = identity(of);
    *NEWEST.write() = Some(Newest { of, rating });
}

/// The last rating given, when it was given to `of`; the caller runs again when another is.
pub fn newest_rating(of: &Thread) -> Option<Newest> {
    let of = identity(of);
    NEWEST.read().clone().filter(|newest| newest.of == of)
}
