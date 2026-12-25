/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:11.040101
+ Revised: 	2026/12/25 02:17:11.040101
*/

//! Whose email address is being confirmed, and why it is asked.

use std::fmt;

/// Why the confirmation screen is open.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Why {
    /// The account was just made.
    SignedUp,
    /// Signing in is refused until the address is confirmed.
    Refused,
    /// A signed-in reader still has to.
    Reminded,
    /// A signed-in reader may, and need not.
    Offered,
}

impl Why {
    /// Whether the reader is signed in, so the session says who they are.
    #[must_use]
    pub const fn has_session(self) -> bool {
        matches!(self, Self::Reminded | Self::Offered)
    }
}

/// A password on its way to the next screen. It is never printed.
#[derive(Clone, PartialEq, Eq)]
pub struct Password(pub String);

impl fmt::Debug for Password {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("Password(…)")
    }
}

/// What the confirmation screen needs to know.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Confirming {
    /// Why it is open.
    pub why: Why,
    /// What signs in: a username, or the address.
    pub username: String,
    /// The password, for an account without a session.
    pub password: Option<Password>,
    /// The current address; empty when it isn't known.
    pub email: String,
    /// The address asked for in its place.
    pub pending: Option<String>,
    /// Days left to sign in without confirming, when the server says.
    pub days_left: Option<i32>,
}

#[cfg(test)]
mod tests {
    use super::Password;

    #[test]
    fn a_password_is_never_printed() {
        assert!(!format!("{:?}", Password("secret".into())).contains("secret"));
    }
}
