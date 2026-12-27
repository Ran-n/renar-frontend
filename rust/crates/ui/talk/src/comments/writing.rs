/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:43.993994
+ Revised: 	2026/12/27 23:47:05.900127
*/

//! What the reader is writing under a title and which threads they opened. It lives above the screens: one that is
//! built again takes up the half-typed comment, the half-typed replies and the open threads of the one before.

use dioxus::prelude::*;
use renar_platform_api::Thread;
use renar_ui_shared::Account;

use super::drafts::{Draft, Place, change, clear, clear_reply, take_up};
use crate::identity::identity;

static DRAFTS: GlobalSignal<Vec<Draft>> = Signal::global(Vec::new);

/// The draft of the discussion on screen.
#[derive(Clone, Copy, PartialEq)]
pub struct Writing(CopyValue<Place>);

/// The draft of `thread`, for as long as the caller is drawn.
pub fn use_writing(thread: &Thread) -> Writing {
    let account = use_context::<Account>();
    let writing = use_hook(|| {
        let place = Place {
            reader: account.now().map(|user| user.id),
            thread: identity(thread),
        };
        take_up(&mut DRAFTS.write(), &place);
        Writing(CopyValue::new(place))
    });
    let place = writing.0.cloned();
    use_drop(move || {
        change(&mut DRAFTS.write(), &place, |draft| {
            draft.screens = draft.screens.saturating_sub(1);
        });
    });
    writing
}

/// The draft something was sent from.
pub struct Posting(Place);

impl Posting {
    /// `sent` was posted, as an answer to the comment `to` or to nobody's.
    pub fn done(&self, sent: &str, to: Option<i64>) {
        change(&mut DRAFTS.write(), &self.0, |draft| match to {
            Some(comment) => clear_reply(draft, comment, sent),
            None => clear(draft, sent),
        });
    }
}

impl Writing {
    fn edit(self, edit: impl FnOnce(&mut Draft)) {
        change(&mut DRAFTS.write(), &self.0.read(), edit);
    }

    fn see<T: Default>(self, look: impl FnOnce(&Draft) -> T) -> T {
        let place = self.0.read();
        let drafts = DRAFTS.read();
        let draft = drafts.iter().find(|draft| draft.place == *place);
        draft.map(look).unwrap_or_default()
    }

    /// The comment being written.
    pub fn text(self) -> String {
        let place = self.0.read();
        let drafts = DRAFTS.peek();
        let draft = drafts.iter().find(|draft| draft.place == *place);
        draft.map(|draft| draft.text.clone()).unwrap_or_default()
    }

    /// Which box is on screen; it changes when the box was emptied.
    pub fn round(self) -> u32 {
        self.see(|draft| draft.round)
    }

    /// The box now holds `text`.
    pub fn type_text(self, text: String) {
        self.edit(|draft| draft.text = text);
    }

    /// The draft for something on its way, which can arrive after the screen is gone.
    pub fn posting(self) -> Posting {
        Posting(self.0.cloned())
    }

    /// The reply being written to `comment`; `None` when none is.
    pub fn reply(self, comment: i64) -> Option<String> {
        self.see(|draft| draft.replies.get(&comment).cloned())
    }

    /// The reply to `comment` now holds `text`.
    pub fn type_reply(self, comment: i64, text: String) {
        self.edit(|draft| drop(draft.replies.insert(comment, text)));
    }

    /// Starts a reply to `comment`, or gives up the one being written.
    pub fn toggle_reply(self, comment: i64) {
        self.edit(|draft| {
            if draft.replies.remove(&comment).is_none() {
                draft.replies.insert(comment, String::new());
            }
        });
    }

    /// Whether the replies to `comment` are shown.
    pub fn is_open(self, comment: i64) -> bool {
        self.see(|draft| draft.open.contains(&comment))
    }

    /// Shows the replies to `comment`, or hides them.
    pub fn toggle_open(self, comment: i64) {
        self.edit(|draft| {
            if !draft.open.remove(&comment) {
                draft.open.insert(comment);
            }
        });
    }
}
