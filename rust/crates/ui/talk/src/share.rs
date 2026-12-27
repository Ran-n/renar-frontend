/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.829152
+ Revised: 	2026/12/27 19:43:09.790836
*/

//! The way to the picture somebody shares of a comment or a review. Another part of the app draws it.

use dioxus::prelude::*;
use renar_model_api::{Comment, Review};
use renar_platform_api::{Thread, TitleRef};
use renar_ui_shared::Symbol;

use crate::small::SmallButton;

/// What was written.
#[derive(Debug, Clone, PartialEq)]
pub enum Said {
    /// A comment, with its author's own rating.
    Comment(Box<Comment>),
    /// A review, with its rating.
    Review(Box<Review>),
}

/// What the picture shows.
#[derive(Debug, Clone, PartialEq)]
pub struct ShareCard {
    /// Under what it was written: a title, or one of its episodes.
    pub under: Thread,
    /// The words and who wrote them.
    pub said: Said,
}

impl ShareCard {
    /// A review is always of a whole title.
    pub(crate) fn of_review(title: TitleRef, review: Review) -> Self {
        Self {
            under: Thread {
                title,
                episode: None,
            },
            said: Said::Review(Box::new(review)),
        }
    }
}

/// What makes and shares the picture. The app provides it through the context; without one the button is unavailable.
#[derive(Clone, Copy, PartialEq)]
pub struct Sharer(pub EventHandler<ShareCard>);

/// The button that shares `card`.
#[component]
pub fn Share(card: ShareCard) -> Element {
    let sharer = try_use_context::<Sharer>();
    let press = move |()| {
        if let Some(Sharer(share)) = sharer {
            share.call(card.clone());
        }
    };
    rsx! {
        SmallButton { symbol: Symbol::Share, label: "Share", disabled: sharer.is_none(), onclick: press }
    }
}
