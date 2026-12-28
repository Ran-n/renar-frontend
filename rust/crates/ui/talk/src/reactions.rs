/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.597978
+ Revised: 	2026/12/28 12:03:42.557089
*/

//! Likes and dislikes, of a comment or a review.

use dioxus::prelude::*;
use renar_model_api::{Comment, Review};
use renar_platform_api::{Api, Mark, Post};
use renar_ui_shared::{Icon, Symbol, said_of, use_words};

use crate::home::{Home, Job};

/// How many liked and disliked something, and what the reader did.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct Tally {
    likes: i32,
    dislikes: i32,
    mine: Option<Mark>,
}

/// The reader's mark, of whether they `(liked, disliked)` it.
fn mine((liked, disliked): (bool, bool)) -> Option<Mark> {
    liked
        .then_some(Mark::Like)
        .or_else(|| disliked.then_some(Mark::Dislike))
}

impl From<&Comment> for Tally {
    fn from(comment: &Comment) -> Self {
        Self {
            likes: comment.likes,
            dislikes: comment.dislikes,
            mine: mine((comment.liked_by_me, comment.disliked_by_me)),
        }
    }
}

impl From<&Review> for Tally {
    fn from(review: &Review) -> Self {
        Self {
            likes: review.likes,
            dislikes: review.dislikes,
            mine: mine((review.liked_by_me, review.disliked_by_me)),
        }
    }
}

impl Tally {
    const fn add(&mut self, mark: Option<Mark>, by: i32) {
        match mark {
            Some(Mark::Like) => self.likes += by,
            Some(Mark::Dislike) => self.dislikes += by,
            Some(Mark::Report) | None => {}
        }
    }

    /// The tally once the server has `mine` as the reader's only reaction, also where a refresh already brought it.
    #[must_use]
    pub const fn with(mut self, mine: Option<Mark>) -> Self {
        self.add(self.mine, -1);
        self.mine = mine;
        self.add(self.mine, 1);
        self
    }

    /// Writes it on the comment it is of.
    pub fn put_on_comment(self, comment: &mut Comment) {
        (comment.likes, comment.dislikes) = (self.likes, self.dislikes);
        comment.liked_by_me = self.mine == Some(Mark::Like);
        comment.disliked_by_me = self.mine == Some(Mark::Dislike);
    }

    /// Writes it on the review it is of.
    pub fn put_on_review(self, review: &mut Review) {
        (review.likes, review.dislikes) = (self.likes, self.dislikes);
        review.liked_by_me = self.mine == Some(Mark::Like);
        review.disliked_by_me = self.mine == Some(Mark::Dislike);
    }
}

/// A press on one of the pills.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Press {
    /// The reader reacts so.
    Give(Mark),
    /// They take this one back.
    TakeBack(Mark),
}

impl Press {
    /// The reader's reaction once the server has it.
    const fn leaves(self) -> Option<Mark> {
        match self {
            Self::Give(mark) => Some(mark),
            Self::TakeBack(_) => None,
        }
    }
}

/// Sends a press on a post of the section `home`, one at a time for each post: two that crossed would leave the server
/// with either. `then` gets the reader's reaction once the server has it, in the section, as the row may be gone by then.
pub fn react(home: Home, on: (Post, Press), then: impl FnOnce(Option<Mark>) + 'static) {
    let (post, press) = on;
    let (Post::Comment(id) | Post::Review(id) | Post::Profile(id)) = post;
    let send = move |api: Api| async move {
        match press {
            Press::Give(mark) => api.mark(post, mark).await,
            Press::TakeBack(mark) => api.unmark(post, mark).await,
        }
    };
    home.once(Job::React(id), send, move |()| then(press.leaves()));
}

/// The two pills of the post with the id `post`, of the section `home`. Neither can be pressed while one is on its way.
#[component]
pub fn Reactions(
    home: Home,
    post: i64,
    of: String,
    tally: Tally,
    onpress: EventHandler<Press>,
) -> Element {
    let sending = use_memo(move || home.is_busy(Job::React(post)));
    rsx! {
        for mark in [Mark::Like, Mark::Dislike] {
            Pill { key: "{mark:?}", of: of.clone(), mark, tally, sending: sending(), onpress }
        }
    }
}

const fn look(mark: Mark, tally: Option<Mark>) -> (Symbol, &'static str) {
    match (mark, tally) {
        (Mark::Like, Some(_)) => (Symbol::ThumbUp, "Unlike"),
        (Mark::Like, None) => (Symbol::ThumbUpOutline, "Like"),
        (_, Some(_)) => (Symbol::ThumbDown, "Remove dislike"),
        (_, None) => (Symbol::ThumbDownOutline, "Dislike"),
    }
}

#[component]
fn Pill(
    of: String,
    mark: Mark,
    tally: Tally,
    sending: bool,
    onpress: EventHandler<Press>,
) -> Element {
    let words = use_words();
    let on = tally.mine == Some(mark);
    let count = if mark == Mark::Like {
        tally.likes
    } else {
        tally.dislikes
    };
    let (symbol, label) = look(mark, on.then_some(mark));
    let label = words.tr(label);
    let named = said_of(&format!("{label} {count}"), &of);
    let press = if on {
        Press::TakeBack(mark)
    } else {
        Press::Give(mark)
    };
    rsx! {
        button {
            class: if mark == Mark::Like { "talk-pill like" } else { "talk-pill dislike" },
            r#type: "button", title: label, aria_label: named, aria_pressed: on, disabled: sending,
            onclick: move |_| onpress.call(press),
            Icon { symbol, size: 15 }
            if count != 0 {
                span { "{count}" }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::Comment;
    use renar_platform_api::Mark;

    use super::Tally;

    const NONE: Tally = Tally {
        likes: 3,
        dislikes: 1,
        mine: None,
    };

    #[test]
    fn a_reaction_a_refresh_already_brought_counts_once() {
        for mark in [Mark::Like, Mark::Dislike] {
            let marked = NONE.with(Some(mark));
            assert_eq!(marked.with(Some(mark)), marked);
            assert_eq!(marked.with(None), NONE);
            assert_eq!(NONE.with(None), NONE);
        }
    }

    #[test]
    fn the_other_press_moves_the_reaction() {
        let liked = NONE.with(Some(Mark::Like));
        assert_eq!((liked.likes, liked.dislikes), (4, 1));
        let moved = liked.with(Some(Mark::Dislike));
        assert_eq!((moved.likes, moved.dislikes), (3, 2));
        assert_eq!(moved, NONE.with(Some(Mark::Dislike)));
    }

    #[test]
    fn a_comment_keeps_what_was_written_on_it() {
        let mut comment = Comment::default();
        let tally = Tally::from(&comment).with(Some(Mark::Dislike));
        tally.put_on_comment(&mut comment);
        assert_eq!(Tally::from(&comment), tally);
        assert!(comment.disliked_by_me && !comment.liked_by_me);
    }
}
