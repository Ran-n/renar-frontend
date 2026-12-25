/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:34.997482
+ Revised: 	2026/12/25 02:50:34.997482
*/

//! How others are drawn, from what the server says of them.

use renar_model_api::{FeedEntry, PublicUser};
use renar_ui_profile::Face;

/// How `user` is drawn.
pub fn face_of(user: &PublicUser) -> Face {
    Face {
        name: user.username.clone(),
        avatar: user.avatar.clone(),
        ring: user.ring_color.clone(),
        colour: user.name_color.clone(),
        background: user.background.clone().filter(|path| !path.is_empty()),
        badge: user.badge.clone(),
        is_reviewer: user.is_reviewer,
        is_tester: user.is_tester,
    }
}

/// How the name of who did `entry` is drawn; the feed has no pictures of people.
pub fn face_in(entry: &FeedEntry) -> Face {
    Face {
        name: entry.username.clone(),
        colour: entry.name_color.clone(),
        badge: entry.badge.clone(),
        is_reviewer: entry.is_reviewer,
        is_tester: entry.is_tester,
        ..Face::default()
    }
}
