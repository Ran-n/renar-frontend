/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:08.278254
+ Revised: 	2026/12/29 09:25:36.601544
*/

//! Who gets the codes of one account: the address it moves to when it is changing, else the one it has.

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
}

impl Target {
    /// The codes of the signed-in `user`.
    #[must_use]
    pub fn of(user: &User) -> Self {
        Self {
            username: user.username.clone(),
            email: user.email.clone(),
            pending: user.pending_email.clone(),
        }
    }

    pub fn new(who: &Confirming) -> Self {
        Self {
            username: who.username.clone(),
            email: who.email.clone(),
            pending: who.pending.clone(),
        }
    }

    /// When `last` went out, if it is this account's.
    pub(super) fn sent_at(&self, last: Option<&Stamp>) -> Option<u64> {
        last?.found_by(self.owner())
    }

    /// A code was sent just now; answers when.
    pub fn sent(&self, settings: &Settings) -> u64 {
        let stamp = Stamp::new(now(), self.owner());
        stamp::save(settings, &stamp);
        stamp.at
    }

    /// Where the code went, when it is known.
    pub(super) fn address(&self) -> Option<&str> {
        let known = Some(self.email.as_str()).filter(|email| !email.is_empty());
        self.pending.as_deref().or(known)
    }

    /// The address was replaced: the old one no longer signs in either.
    pub(super) fn corrected(&mut self, email: &str) {
        if normal(&self.username) == normal(&self.email) {
            email.clone_into(&mut self.username);
        }
        email.clone_into(&mut self.email);
    }

    /// What a code of this account is known by: its address, or the name while that isn't known.
    fn owner(&self) -> &str {
        self.address().unwrap_or(&self.username)
    }
}

#[cfg(test)]
mod tests {
    use super::Target;
    use crate::confirm::stamp::Stamp;

    fn target(username: &str, email: &str, pending: Option<&str>) -> Target {
        Target {
            username: username.into(),
            email: email.into(),
            pending: pending.map(str::to_owned),
        }
    }

    #[test]
    fn the_code_of_a_change_goes_to_the_new_address() {
        let changing = target("reader", "old@example.org", Some("new@example.org"));
        assert_eq!(changing.address(), Some("new@example.org"));
        let sent = Stamp::new(7, changing.owner());
        assert_eq!(changing.sent_at(Some(&sent)), Some(7));
        let called_off = target("reader", "old@example.org", None);
        assert_eq!(called_off.sent_at(Some(&sent)), None);
    }

    #[test]
    fn a_code_of_another_account_is_left_alone() {
        let other = Stamp::new(7, target("other", "other@example.org", None).owner());
        let mine = target("reader", "reader@example.org", None);
        assert_eq!(mine.sent_at(Some(&other)), None);
        assert_eq!(mine.sent_at(None), None);
        let unknown = target("reader", "", None);
        assert_eq!((unknown.address(), unknown.owner()), (None, "reader"));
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
