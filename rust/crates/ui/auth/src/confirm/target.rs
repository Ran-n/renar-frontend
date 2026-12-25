/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:08.278254
+ Revised: 	2026/12/25 02:17:08.278254
*/

//! Who gets the codes of one account. Changing an address asks the current one first, and the new one, the second step,
//! only once that was authorised.

use renar_model_api::User;
use renar_platform_settings::Settings;
use renar_ui_shared::Confirming;

use super::stamp::{self, Stamp, normal, now};

/// Who gets them.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Target {
    /// What was typed to sign in: an address, perhaps.
    pub(super) username: String,
    /// The current address; empty while it isn't known.
    pub(super) email: String,
    /// The address asked for in its place.
    pending: Option<String>,
    /// The code went to the new address.
    pub(super) second: bool,
}

impl Target {
    /// The codes of the signed-in `user`.
    #[must_use]
    pub fn of(user: &User) -> Self {
        Self {
            username: user.username.clone(),
            email: user.email.clone(),
            pending: user.pending_email.clone(),
            second: false,
        }
    }

    pub fn new(who: &Confirming) -> Self {
        Self {
            username: who.username.clone(),
            email: who.email.clone(),
            pending: who.pending.clone(),
            second: false,
        }
    }

    /// Whether `last` went to the new address of a change.
    #[must_use]
    pub fn is_at_second_step(&self, last: Option<&Stamp>) -> bool {
        last.is_some_and(|last| last.found_by(&self.second_step_owners()).is_some())
    }

    /// Takes up `last` when it is this account's, at its step; answers when it went out.
    pub(super) fn take_up(&mut self, last: Option<&Stamp>) -> Option<u64> {
        let last = last?;
        let second = last.found_by(&self.second_step_owners());
        self.second = second.is_some();
        second.or_else(|| last.found_by(&[self.first_step_owner()]))
    }

    /// A code was sent just now; answers when.
    pub fn sent(&self, settings: &Settings) -> u64 {
        let stamp = self.stamp(now());
        stamp::save(settings, &stamp);
        stamp.at
    }

    fn stamp(&self, at: u64) -> Stamp {
        if self.second {
            let mut owners = self.marks();
            owners.extend(self.pending.clone());
            Stamp::new(at, &owners)
        } else {
            Stamp::new(at, &[self.first_step_owner()])
        }
    }

    /// Where the code went, when it is known.
    pub(super) fn address(&self) -> Option<&str> {
        if self.second {
            self.pending.as_deref()
        } else {
            Some(self.email.as_str()).filter(|email| !email.is_empty())
        }
    }

    /// The address was replaced: the old one no longer signs in either.
    pub(super) fn corrected(&mut self, email: &str) {
        if normal(&self.username) == normal(&self.email) {
            email.clone_into(&mut self.username);
        }
        email.clone_into(&mut self.email);
    }

    fn first_step_owner(&self) -> String {
        if self.email.is_empty() {
            self.username.clone()
        } else {
            self.email.clone()
        }
    }

    fn second_step_owners(&self) -> Vec<String> {
        match &self.pending {
            Some(pending) => vec![pending.clone()],
            None => self.marks(),
        }
    }

    /// What finds a second step's code where its address isn't known: a refused sign-in. Not addresses.
    fn marks(&self) -> Vec<String> {
        let names = [&self.username, &self.email];
        let known = names.into_iter().filter(|name| !name.is_empty());
        known.map(|name| format!("{name} second step")).collect()
    }
}

#[cfg(test)]
mod tests {
    use super::Target;

    fn target(username: &str, email: &str, pending: Option<&str>) -> Target {
        Target {
            username: username.into(),
            email: email.into(),
            pending: pending.map(str::to_owned),
            second: false,
        }
    }

    #[test]
    fn a_code_is_taken_up_at_the_step_it_was_sent_for() {
        let mut changing = target("reader", "old@example.org", Some("new@example.org"));
        let first = changing.stamp(7);
        assert_eq!(changing.take_up(Some(&first)), Some(7));
        assert_eq!(changing.address(), Some("old@example.org"));
        changing.second = true;
        let second = changing.stamp(8);
        changing.second = false;
        assert_eq!(changing.take_up(Some(&second)), Some(8));
        assert_eq!(changing.address(), Some("new@example.org"));
        // a refused sign-in doesn't know the new address, and still finds it
        let mut refused = target("reader", "", None);
        assert!(refused.is_at_second_step(Some(&second)));
        assert_eq!(refused.take_up(Some(&second)), Some(8));
        assert_eq!(refused.address(), None);
    }

    #[test]
    fn a_code_of_another_account_is_left_alone() {
        let other = target("other", "other@example.org", None).stamp(7);
        let mut mine = target("reader", "reader@example.org", None);
        assert_eq!(mine.take_up(Some(&other)), None);
        assert_eq!(mine.take_up(None), None);
        assert!(!mine.second);
    }

    #[test]
    fn a_corrected_address_signs_in_when_the_old_one_did() {
        let mut by_address = target("Old@example.org", "old@example.org", None);
        by_address.corrected("new@example.org");
        assert_eq!(by_address.username, "new@example.org");
        let mut by_name = target("reader", "old@example.org", None);
        by_name.corrected("new@example.org");
        assert_eq!(
            (by_name.username.as_str(), by_name.address()),
            ("reader", Some("new@example.org"))
        );
    }
}
