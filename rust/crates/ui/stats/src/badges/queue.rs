/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:36.722051
+ Revised: 	2026/12/29 15:35:25.962105
*/

//! The badges whose card is still to be shown. The server says which: after signing in, and when it tells that one was
//! earned. The card opens over the next screen it may cover, once no dialog is open on it, and going on or back from it notes the badge as seen.

use std::collections::{BTreeMap, HashSet};

use dioxus::prelude::*;
use renar_model_api::Badge;
use renar_platform_api::Api;
use renar_ui_shared::{Dialogs, Nav, Screen};

use super::words::public;
use crate::see_through;

/// Where the card's screen is.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Card {
    Closed,
    /// It was asked for and isn't there yet.
    Opening,
    Shown,
    /// Its badge is being noted as seen.
    Leaving,
}

/// Where the reader goes from a card.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Next {
    /// To the next card, or back.
    Close,
    /// To the badge's own screen.
    View,
}

/// The badges to celebrate, shared through the context.
#[derive(Clone, Copy, PartialEq)]
pub struct BadgeQueue {
    waiting: Signal<Vec<Badge>>,
    /// Those a card was made for: each has one a session, also when noting it as seen failed.
    offered: Signal<HashSet<i64>>,
    /// What the card shows.
    shown: Signal<Option<Badge>>,
    card: Signal<Card>,
    /// Counts the cards opened: a badge noted late moves only its own card on.
    turn: Signal<u64>,
    /// The badges opened up close, by the key their screen has: every tier of each.
    close: Signal<BTreeMap<String, Vec<Badge>>>,
}

/// Whether a card may cover `screen`. One badge at a time, and none before the reader is in.
const fn may_cover(screen: &Screen) -> bool {
    !matches!(
        screen,
        Screen::SignIn
            | Screen::SignUp
            | Screen::ConfirmEmail(_)
            | Screen::Authenticator(_)
            | Screen::Welcome
            | Screen::Badge(_)
            | Screen::BadgeCard
    )
}

/// Notes `badge` as seen, also when the app moves on meanwhile.
async fn tell(api: Api, badge: i64) {
    let write = async move { api.mark_badges_seen(&[badge]).await };
    if let Err(error) = see_through(write).await {
        tracing::warn!(%error, badge, "a badge couldn't be noted as seen; the next start shows it again");
    }
}

impl BadgeQueue {
    /// No badge yet. Call it inside a component.
    #[must_use]
    pub fn new() -> Self {
        Self {
            waiting: Signal::new(Vec::new()),
            offered: Signal::new(HashSet::new()),
            shown: Signal::new(None),
            card: Signal::new(Card::Closed),
            turn: Signal::new(0),
            close: Signal::new(BTreeMap::new()),
        }
    }

    /// Forgets everything: another account may sign in next.
    pub fn reset(mut self) {
        self.waiting.set(Vec::new());
        self.offered.set(HashSet::new());
        self.shown.set(None);
        self.card.set(Card::Closed);
        *self.turn.write() += 1;
        self.close.set(BTreeMap::new());
    }

    /// Asks the server for new badges. Call it when it says that one was earned.
    pub fn check(self) {
        spawn(async move {
            match consume_context::<Api>().unseen_badges().await {
                Ok(unseen) => self.add(unseen.into_iter().map(public).collect()),
                // the next badge, or the next start, asks again
                Err(error) => tracing::warn!(%error, "could not ask for new badges"),
            }
        });
    }

    fn add(mut self, unseen: Vec<Badge>) {
        let mut fresh = unseen;
        fresh.retain(|badge| !self.offered.peek().contains(&badge.id));
        if fresh.is_empty() {
            return;
        }
        self.offered
            .write()
            .extend(fresh.iter().map(|badge| badge.id));
        self.waiting.write().extend(fresh);
    }

    fn take(mut self) -> Option<Badge> {
        if self.waiting.peek().is_empty() {
            return None;
        }
        Some(self.waiting.write().remove(0))
    }

    /// The badge on the card, and whether it is being left.
    pub(super) fn on_card(self) -> (Option<Badge>, bool) {
        (
            self.shown.read().clone(),
            *self.card.read() == Card::Leaving,
        )
    }

    /// `open` is the open screen: a card left with Back was seen all the same, and what waited for a screen it may cover
    /// opens now.
    fn follow(mut self, nav: Nav, open: &Screen) {
        let card = *self.card.peek();
        if *open == Screen::BadgeCard {
            if card == Card::Opening {
                self.card.set(Card::Shown);
            }
            return;
        }
        if card != Card::Closed {
            self.card.set(Card::Closed);
        }
        if card == Card::Shown
            && let Some(badge) = self.take()
        {
            spawn(tell(consume_context::<Api>(), badge.id));
        }
        // read, not peeked: a badge that comes while this screen is open runs this again
        let first = self.waiting.read().first().cloned();
        // a dialog, and what is typed in it, isn't covered: its closing runs this again
        let is_free = !consume_context::<Dialogs>().any(nav);
        if first.is_some() && is_free && may_cover(open) {
            self.shown.set(first);
            self.card.set(Card::Opening);
            *self.turn.write() += 1;
            nav.go(Screen::BadgeCard);
        }
    }

    /// Notes the badge on the card as seen and goes on to `next`.
    pub(super) fn go_on(mut self, next: Next) {
        let card = *self.card.peek();
        if card == Card::Closed {
            consume_context::<Nav>().back(); // opened without a badge to show
        }
        if card != Card::Shown {
            return;
        }
        self.card.set(Card::Leaving);
        let (turn, badge) = (*self.turn.peek(), self.take());
        spawn(async move {
            if let Some(badge) = &badge {
                tell(consume_context::<Api>(), badge.id).await;
            }
            let still_there = *self.turn.peek() == turn && *self.card.peek() == Card::Leaving;
            if still_there {
                self.leave(next, badge);
            }
        });
    }

    fn leave(mut self, next: Next, badge: Option<Badge>) {
        let nav = consume_context::<Nav>();
        let following = self.waiting.peek().first().cloned();
        match (next, badge) {
            (Next::View, Some(badge)) => {
                self.card.set(Card::Closed);
                // it takes the card's place, so back goes to where the reader was
                nav.replace(self.up_close(vec![badge]));
            }
            _ if following.is_some() => {
                self.shown.set(following);
                self.card.set(Card::Shown);
            }
            _ => {
                self.card.set(Card::Closed);
                nav.back();
            }
        }
    }

    /// The screen of one badge, whose `tiers` it keeps for it.
    pub(super) fn up_close(mut self, tiers: Vec<Badge>) -> Screen {
        let key = tiers
            .first()
            .map(|badge| badge.id.to_string())
            .unwrap_or_default();
        self.close.write().insert(key.clone(), tiers);
        Screen::Badge(key)
    }

    /// The tiers kept for the screen with `key`.
    pub(super) fn tiers(self, key: &str) -> Vec<Badge> {
        self.close.read().get(key).cloned().unwrap_or_default()
    }
}

impl Default for BadgeQueue {
    fn default() -> Self {
        Self::new()
    }
}

/// Opens the cards for as long as somebody is signed in. It draws nothing: put it where the session is kept.
#[component]
pub fn BadgeCards() -> Element {
    let queue = use_context::<BadgeQueue>();
    let nav = use_context::<Nav>();
    use_hook(|| {
        queue.reset();
        queue.check();
    });
    use_effect(move || {
        let open = nav.layers().into_iter().find(|layer| layer.open);
        if let Some(open) = open {
            queue.follow(nav, &open.screen);
        }
    });
    rsx! {}
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_ui_shared::testing::{settle, use_app};
    use renar_ui_shared::{Dialog, Nav, Screen};

    use super::{BadgeCards, BadgeQueue, may_cover};

    /// Its card opened over the dialog, which went on answering Back and Tab from under it.
    #[test]
    fn a_card_waits_until_the_open_dialog_is_closed() {
        fn app() -> Element {
            use_app();
            use_context_provider(BadgeQueue::new);
            let open = use_context_provider(|| Signal::new(true));
            rsx! {
                BadgeCards {}
                if open() {
                    Dialog { title: "Delete list?", onclose: |()| {}, actions: rsx! {} }
                }
            }
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        settle(&mut dom);
        let has_card = |dom: &VirtualDom| {
            dom.in_scope(ScopeId::APP, || {
                consume_context::<Nav>().has(&Screen::BadgeCard)
            })
        };
        let badge = serde_json::from_value(serde_json::json!({
            "id": 7, "code": "streak", "tier": 1, "count": 7, "earned_at": "2026-12-24T20:00:00Z", "title": null,
            "is_complete": false
        }));
        dom.in_scope(ScopeId::APP, || {
            consume_context::<BadgeQueue>().add(vec![badge.expect("a badge")]);
        });
        settle(&mut dom);
        assert!(!has_card(&dom));
        dom.in_scope(ScopeId::APP, || {
            consume_context::<Signal<bool>>().set(false);
        });
        settle(&mut dom);
        assert!(has_card(&dom));
    }

    #[test]
    fn a_card_never_covers_signing_in_the_tour_or_another_badge() {
        for screen in [
            Screen::SignIn,
            Screen::Welcome,
            Screen::Badge("7".into()),
            Screen::BadgeCard,
        ] {
            assert!(!may_cover(&screen), "{screen:?}");
        }
        assert!(may_cover(&Screen::Library));
        assert!(may_cover(&Screen::Diary));
    }
}
