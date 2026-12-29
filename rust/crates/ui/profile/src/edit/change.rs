/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:32.495562
+ Revised: 	2026/12/29 10:17:06.524333
*/

//! What of the name and the address is sent, and what the answer means.

use renar_model_api::{ProfileUpdate, User};

use super::row::{Which, same_address};

/// Whether saving `email` sent a code there: the server answers a change that waits, or already the new address when the
/// one before was never confirmed.
pub fn waits(user: &User, email: Option<&String>) -> bool {
    let unproven = Some(user.email.as_str()).filter(|_| !user.email_confirmed);
    let waiting = user.pending_email.as_deref().or(unproven);
    email.is_some_and(|email| waiting.is_some_and(|waiting| same_address(waiting, email)))
}

impl Which {
    /// Whether `change` has it.
    pub const fn changed_by(self, change: &ProfileUpdate) -> bool {
        match self {
            Self::Name => change.username.is_some(),
            Self::Email => change.email.is_some(),
        }
    }
}

/// The change that saves `fields` and nothing else.
pub fn change(fields: impl IntoIterator<Item = (Which, String)>) -> ProfileUpdate {
    let mut change = ProfileUpdate::default();
    for (which, text) in fields {
        match which {
            Which::Name => change.username = Some(text),
            Which::Email => change.email = Some(text),
        }
    }
    change
}

#[cfg(test)]
mod tests {
    use renar_model_api::{ProfileUpdate, User};

    use super::{Which, change, waits};

    fn user(pending: Option<&str>) -> User {
        User {
            username: "reader".into(),
            email: "reader@example.org".into(),
            pending_email: pending.map(str::to_owned),
            ..User::default()
        }
    }

    #[test]
    fn the_current_address_is_never_taken_for_a_new_one() {
        assert!(Which::Email.is_stored(" Reader@Example.org", &user(None)));
        assert!(Which::Name.is_stored("reader ", &user(None)));
        assert!(!Which::Name.is_stored("Reader", &user(None)));
        assert_eq!(
            Which::Email.clean(" new. one@example.org "),
            "new.one@example.org"
        );
        assert_eq!(Which::Name.clean(" ana lopez "), "ana lopez");
    }

    #[test]
    fn a_code_was_sent_only_for_the_address_just_asked_for() {
        let asked = "New@example.org".to_owned();
        assert!(waits(&user(Some("new@example.org")), Some(&asked)));
        assert!(!waits(&user(Some("other@example.org")), Some(&asked)));
        assert!(
            !waits(&user(Some("new@example.org")), None),
            "only the name was saved"
        );
        assert!(!waits(&user(None), Some(&asked)));
        let mut mended = User {
            email: asked.clone(),
            ..user(None)
        };
        assert!(waits(&mended, Some(&asked)), "it was never confirmed");
        mended.email_confirmed = true;
        assert!(!waits(&mended, Some(&asked)));
    }

    #[test]
    fn only_the_fields_given_are_sent() {
        let expected = ProfileUpdate {
            username: Some("other".into()),
            ..ProfileUpdate::default()
        };
        assert_eq!(change([(Which::Name, "other".to_owned())]), expected);
        assert_eq!(change([]), ProfileUpdate::default());
    }
}
