/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:56:32.678273
+ Revised: 	2026/12/24 23:00:20.580347
*/

//! The "are you a person" check of signing up: a page of the server's, shown in a frame, that tells the server when it is
//! solved. The app asks the server for the token until it has one.

use serde::Deserialize;

use crate::client::BASE;
use crate::{Api, ApiError};

/// Which look the check's page takes.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Look {
    /// Dark on light.
    Light,
    /// Light on dark.
    Dark,
}

/// One check, good for ten minutes and one sign-up.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct HumanCheck {
    session_id: String,
}

#[derive(Deserialize)]
struct Solved {
    token: Option<String>,
}

impl HumanCheck {
    /// The page to show in a frame.
    #[must_use]
    pub fn page(&self, look: Look) -> String {
        let theme = match look {
            Look::Light => "light",
            Look::Dark => "dark",
        };
        format!(
            "{BASE}/auth/turnstile-widget/{}?theme={theme}",
            self.session_id
        )
    }
}

impl Api {
    /// Starts a check.
    ///
    /// # Errors
    /// See [`ApiError`]; also when the server has the check switched off.
    pub async fn start_human_check(&self) -> Result<HumanCheck, ApiError> {
        self.send(self.http().post(format!("{BASE}/auth/turnstile-session")))
            .await
    }

    /// The token of a solved check, which the sign-up sends on; `None` while it isn't solved.
    ///
    /// # Errors
    /// See [`ApiError`].
    pub async fn human_token(&self, check: &HumanCheck) -> Result<Option<String>, ApiError> {
        let path = format!("/auth/turnstile-token/{}", check.session_id);
        self.get::<Solved>(&path, &[])
            .await
            .map(|solved| solved.token)
    }
}

#[cfg(test)]
mod tests {
    use super::{HumanCheck, Look};

    #[test]
    fn the_page_follows_the_theme() {
        let check = HumanCheck {
            session_id: "abc".into(),
        };
        assert!(
            check
                .page(Look::Dark)
                .ends_with("/auth/turnstile-widget/abc?theme=dark")
        );
        assert!(check.page(Look::Light).ends_with("?theme=light"));
    }
}
