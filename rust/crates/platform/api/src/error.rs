/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:13.041378
+ Revised: 	2026/12/24 23:00:18.089095
*/

//! What can go wrong with a request, in the words the screens show.

/// A request that failed. Its text is shown to the reader as it is.
#[derive(Debug, Clone, PartialEq, Eq, thiserror::Error)]
pub enum ApiError {
    /// The server couldn't be reached.
    #[error("Cannot reach server")]
    Unreachable,
    /// Not signed in, or no longer.
    #[error("Wrong username or password")]
    SignedOut,
    /// The account needs its authenticator code next, which this version doesn't ask for.
    #[error("This test version can't sign in an account with an authenticator")]
    NeedsCode,
    /// The server refused or failed.
    #[error("The server had a problem. Try again.")]
    Server,
}

impl From<reqwest::Error> for ApiError {
    fn from(error: reqwest::Error) -> Self {
        // the address can carry what the reader searched for, so it stays out of the log
        let error = error.without_url();
        tracing::warn!(%error, "request failed");
        if error.is_decode() || error.is_body() {
            Self::Server
        } else {
            Self::Unreachable
        }
    }
}
