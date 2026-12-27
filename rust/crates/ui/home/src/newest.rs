/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:29.507821
+ Revised: 	2026/12/25 10:20:09.589143
*/

//! The newest choice of one setting wins.
//!
//! The server answers requests in no fixed order, so two quick picks could end with the older value stored. A choice
//! made while a request is on its way waits here for its answer and goes out then: one request at a time, and the
//! server ends on the reader's last choice.

/// A choice on its way to the server.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Sent<T> {
    number: u64,
    /// What is asked for.
    pub value: T,
}

/// What an answer means.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Heard<T> {
    /// Whether it answers the newest choice, and not one overtaken meanwhile.
    pub newest: bool,
    /// The newer choice to send now.
    pub next: Option<Sent<T>>,
}

/// The choices of one setting.
#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct Newest<T> {
    number: u64,
    value: T,
    confirmed: T,
    on_its_way: bool,
    /// The number of the last one that went out.
    sent: u64,
}

impl<T: Clone + PartialEq> Newest<T> {
    /// Nothing chosen yet over the `stored` value.
    #[must_use]
    pub fn new(stored: T) -> Self {
        Self {
            number: 0,
            value: stored.clone(),
            confirmed: stored,
            on_its_way: false,
            sent: 0,
        }
    }

    /// The newest choice, saved or not; the stored value again once saving it failed.
    #[must_use]
    pub const fn value(&self) -> &T {
        &self.value
    }

    /// The last value the server took.
    #[must_use]
    pub const fn confirmed(&self) -> &T {
        &self.confirmed
    }

    /// Takes the value the account holds now. Nothing changes while a request is on its way: its answer decides.
    pub fn reset_to(&mut self, stored: T) {
        if !self.on_its_way {
            self.value = stored.clone();
            self.confirmed = stored;
        }
    }

    /// Makes `value` the newest choice. Answers what to send now: nothing when it is the newest already, or when a
    /// request is on its way.
    #[must_use]
    pub fn choose(&mut self, value: T) -> Option<Sent<T>> {
        if value == self.value {
            return None;
        }
        self.number += 1;
        self.value = value;
        if self.on_its_way {
            return None;
        }
        self.on_its_way = true;
        Some(self.newest())
    }

    /// Whether the newest choice still waits for the answer to an older one.
    #[must_use]
    pub const fn is_waiting(&self) -> bool {
        self.on_its_way && self.sent != self.number
    }

    fn newest(&mut self) -> Sent<T> {
        self.sent = self.number;
        Sent {
            number: self.number,
            value: self.value.clone(),
        }
    }

    /// Notes the server's `answer` to `sent`.
    pub fn answered<A, E>(&mut self, sent: &Sent<T>, answer: &Result<A, E>) -> Heard<T> {
        let newest = sent.number == self.number;
        if answer.is_ok() {
            self.confirmed = sent.value.clone();
        } else if newest {
            self.value = self.confirmed.clone();
        }
        self.on_its_way = !newest;
        Heard {
            newest,
            next: (!newest).then(|| self.newest()),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::Newest;

    const FINE: Result<(), ()> = Ok(());
    const FAILED: Result<(), ()> = Err(());

    #[test]
    fn a_choice_made_meanwhile_waits_and_goes_out_after_the_answer() {
        let mut saves = Newest::new('a');
        let first = saves.choose('b').expect("sent at once");
        assert_eq!(saves.choose('c'), None);
        assert_eq!(saves.choose('d'), None);
        assert!(saves.is_waiting());
        let heard = saves.answered(&first, &FINE);
        assert!(!heard.newest);
        assert_eq!((*saves.value(), *saves.confirmed()), ('d', 'b'));
        let last = heard.next.expect("the newest goes out");
        assert_eq!(last.value, 'd');
        assert!(!saves.is_waiting());
        let heard = saves.answered(&last, &FINE);
        assert!(heard.newest && heard.next.is_none());
        assert_eq!(*saves.confirmed(), 'd');
    }

    #[test]
    fn a_failed_newest_choice_goes_back_to_what_the_server_holds() {
        let mut saves = Newest::new('a');
        let first = saves.choose('b').expect("sent at once");
        let _ = saves.choose('c');
        let last = saves.answered(&first, &FINE).next.expect("the newest");
        assert!(saves.answered(&last, &FAILED).newest);
        assert_eq!(*saves.value(), 'b');
    }

    #[test]
    fn a_failure_overtaken_by_a_newer_choice_changes_nothing_on_screen() {
        let mut saves = Newest::new('a');
        let first = saves.choose('b').expect("sent at once");
        let _ = saves.choose('c');
        let heard = saves.answered(&first, &FAILED);
        assert!(!heard.newest);
        assert_eq!((*saves.value(), *saves.confirmed()), ('c', 'a'));
        assert_eq!(heard.next.map(|sent| sent.value), Some('c'));
    }

    #[test]
    fn the_same_choice_is_sent_once_and_again_after_it_failed() {
        let mut saves = Newest::new('a');
        assert_eq!(saves.choose('a'), None);
        let sent = saves.choose('b').expect("sent");
        assert_eq!(saves.choose('b'), None);
        saves.answered(&sent, &FAILED);
        assert!(saves.choose('b').is_some());
    }

    #[test]
    fn a_reload_doesnt_touch_a_choice_on_its_way() {
        let mut saves = Newest::new('a');
        let sent = saves.choose('b').expect("sent");
        saves.reset_to('z');
        assert_eq!((*saves.value(), *saves.confirmed()), ('b', 'a'));
        saves.answered(&sent, &FINE);
        saves.reset_to('z');
        assert_eq!((*saves.value(), *saves.confirmed()), ('z', 'z'));
    }
}
