/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:43.731661
+ Revised: 	2026/12/27 23:47:05.449444
*/

//! What is half written in the discussions, by account and by discussion.

use std::collections::{BTreeMap, BTreeSet};

/// One discussion of one account: what was typed is never shown to the next one signed in.
#[derive(Debug, Clone, PartialEq)]
pub struct Place {
    /// Who writes.
    pub reader: Option<i64>,
    /// What tells the discussion from the others.
    pub thread: String,
}

/// One discussion's.
#[derive(Debug, Clone, PartialEq)]
pub struct Draft {
    /// Where it is written.
    pub place: Place,
    /// How many screens show it now.
    pub screens: u32,
    /// The comment being written.
    pub text: String,
    /// Counts the times the box was emptied: a box keeps its own text, so a new one takes its place.
    pub round: u32,
    /// The replies being written, by the comment they answer.
    pub replies: BTreeMap<i64, String>,
    /// The comments whose replies are shown.
    pub open: BTreeSet<i64>,
}

impl Draft {
    /// Nothing written yet.
    pub const fn new(place: Place) -> Self {
        Self {
            place,
            screens: 0,
            text: String::new(),
            round: 0,
            replies: BTreeMap::new(),
            open: BTreeSet::new(),
        }
    }
}

/// A screen shows `place`: its draft is there from now on, and the ones no screen shows are forgotten.
pub fn take_up(drafts: &mut Vec<Draft>, place: &Place) {
    drafts.retain(|draft| draft.screens > 0 || draft.place == *place);
    if !drafts.iter().any(|draft| draft.place == *place) {
        drafts.push(Draft::new(place.clone()));
    }
    change(drafts, place, |draft| draft.screens += 1);
}

/// Changes the draft of `place`, when there is one.
pub fn change(drafts: &mut [Draft], place: &Place, edit: impl FnOnce(&mut Draft)) {
    if let Some(draft) = drafts.iter_mut().find(|draft| draft.place == *place) {
        edit(draft);
    }
}

/// Empties the box if it still holds what was sent; text typed since stays.
pub fn clear(draft: &mut Draft, sent: &str) {
    if draft.text == sent {
        draft.text.clear();
        draft.round += 1;
    }
}

/// Closes the reply to `comment` if it still holds what was sent; one written on since stays.
pub fn clear_reply(draft: &mut Draft, comment: i64, sent: &str) {
    if draft.replies.get(&comment).is_some_and(|text| text == sent) {
        draft.replies.remove(&comment);
    }
}

#[cfg(test)]
mod tests {
    use super::{Draft, Place, change, clear, clear_reply, take_up};

    fn place(reader: i64, thread: &str) -> Place {
        Place {
            reader: Some(reader),
            thread: thread.into(),
        }
    }

    fn text(drafts: &[Draft], place: &Place) -> Option<String> {
        let draft = drafts.iter().find(|draft| draft.place == *place);
        draft.map(|draft| draft.text.clone())
    }

    #[test]
    fn a_screen_built_again_takes_up_what_was_typed() {
        let (mut drafts, here) = (Vec::new(), place(1, "1"));
        take_up(&mut drafts, &here);
        change(&mut drafts, &here, |draft| draft.text = "half".into());
        change(&mut drafts, &here, |draft| draft.screens = 0);
        take_up(&mut drafts, &here);
        assert_eq!(text(&drafts, &here).as_deref(), Some("half"));
    }

    #[test]
    fn another_account_and_a_discussion_left_behind_find_nothing() {
        let (mut drafts, here) = (Vec::new(), place(1, "1"));
        take_up(&mut drafts, &here);
        change(&mut drafts, &here, |draft| draft.text = "half".into());
        take_up(&mut drafts, &place(2, "1"));
        assert_eq!(text(&drafts, &place(2, "1")).as_deref(), Some(""));
        assert!(text(&drafts, &here).is_some(), "its screen is still built");
        change(&mut drafts, &here, |draft| draft.screens = 0);
        take_up(&mut drafts, &place(2, "2"));
        assert_eq!(text(&drafts, &here), None);
    }

    #[test]
    fn text_typed_after_sending_stays() {
        let mut draft = Draft::new(place(1, "1"));
        draft.text = "one, and more".into();
        clear(&mut draft, "one");
        assert_eq!((draft.text.as_str(), draft.round), ("one, and more", 0));
        clear(&mut draft, "one, and more");
        assert_eq!((draft.text.as_str(), draft.round), ("", 1));
    }

    #[test]
    fn a_reply_written_on_after_sending_stays() {
        let mut draft = Draft::new(place(1, "1"));
        draft.replies = [(7, "one, and more".to_owned()), (8, "other".to_owned())].into();
        clear_reply(&mut draft, 7, "one");
        assert_eq!(draft.replies.len(), 2);
        clear_reply(&mut draft, 7, "one, and more");
        assert_eq!(draft.replies.into_keys().collect::<Vec<_>>(), [8]);
    }
}
