/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 05:51:10.345410
+ Revised: 	2026/12/29 10:17:06.489475
*/

//! An answer about an address or its code that comes when its screen has closed: the server did it all the same, so the
//! next screen has to find the code it sent, and the reader hears what went wrong.

use dioxus::prelude::*;
use renar_model_api::ConfirmEmailResult;
use renar_platform_api::{Api, ApiError};
use renar_platform_settings::Settings;
use renar_ui_shared::{Toasts, Words};

use super::Target;
use super::stamp;
use crate::account::{amend, ended, refresh};

/// Who asked, as the screen knew them.
pub(super) struct Left {
    pub target: Target,
    pub by_session: bool,
}

impl Left {
    /// The address was corrected, or not.
    pub fn corrected(mut self, answer: Result<String, ApiError>) {
        match answer {
            Ok(email) => {
                self.target.corrected(&email);
                if self.by_session {
                    amend(|user| email.clone_into(&mut user.email));
                }
                self.sent("A new code has been sent");
            }
            Err(error) => self.complain(&error),
        }
    }

    /// Another code was sent, or not.
    pub fn resent(self, answer: Result<(), ApiError>) {
        match answer {
            Ok(()) => self.sent("A new code has been sent"),
            Err(error) => self.refused(&error),
        }
    }

    /// The code was taken, or not.
    pub fn confirmed(self, answer: Result<ConfirmEmailResult, ApiError>) {
        match answer {
            Ok(_) => {
                stamp::forget(&consume_context::<Settings>());
                if self.by_session {
                    spawn(read_again());
                }
            }
            Err(error) => self.refused(&error),
        }
    }

    fn sent(&self, news: &'static str) {
        self.target.sent(&consume_context::<Settings>());
        let words = consume_context::<Words>();
        consume_context::<Toasts>().say(words.tr(news));
    }

    /// A 409 says that somebody else got the new address, which ended the change.
    fn refused(&self, error: &ApiError) {
        if matches!(error, ApiError::Refused { status: 409, .. }) {
            stamp::forget(&consume_context::<Settings>());
            if self.by_session {
                spawn(read_again());
            }
        }
        self.complain(error);
    }

    fn complain(&self, error: &ApiError) {
        if !(self.by_session && ended(error)) {
            let words = consume_context::<Words>();
            consume_context::<Toasts>().complain(words.error(error));
        }
    }
}

/// The reminders go once the account says that no address waits to be confirmed.
pub(super) async fn read_again() {
    if let Err(error) = refresh(&consume_context::<Api>()).await {
        tracing::warn!(%error, "the account couldn't be read again");
    }
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_model_api::User;
    use renar_platform_api::ApiError;
    use renar_platform_settings::Settings;
    use renar_ui_shared::Toasts;
    use renar_ui_shared::testing::use_app;

    use super::super::{Target, stamp};
    use super::Left;

    fn left() -> Left {
        let user = User {
            username: "reader".into(),
            email: "old@example.org".into(),
            ..User::default()
        };
        Left {
            target: Target::of(&user),
            by_session: false,
        }
    }

    fn after(answer: Result<String, ApiError>) -> (bool, Option<String>) {
        fn app() -> Element {
            use_app();
            use_context_provider(Settings::default);
            rsx! {}
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        dom.in_scope(ScopeId::APP, || {
            left().corrected(answer);
            let settings = consume_context::<Settings>();
            let sent = settings.get::<u64>(stamp::SENT_AT).is_some();
            (sent, consume_context::<Toasts>().now())
        })
    }

    #[test]
    fn a_correction_answered_after_leaving_is_kept_and_told() {
        let (sent, said) = after(Ok("new@example.org".into()));
        assert!(sent);
        assert_eq!(said.as_deref(), Some("A new code has been sent"));
        let (sent, said) = after(Err(ApiError::Malformed));
        assert!(!sent && said.is_some());
    }
}
