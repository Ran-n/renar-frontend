/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:09.069956
+ Revised: 	2026/12/28 12:03:41.518093
*/

//! What the set-up does: ask for a secret, send its first code.

use dioxus::prelude::*;
use renar_model_api::AuthenticatorSecret;
use renar_platform_api::{Api, ApiError, Challenge, Proof};
use renar_ui_shared::{Words, outlive_or, use_words};

use crate::account::{amend, end_half_session, ended};
use crate::fresh::fresh;
use crate::qr::Qr;
use crate::saved::type_again;
use crate::typed;

/// A secret as it is shown.
#[derive(Debug, Clone, PartialEq)]
pub(super) struct Key {
    pub secret: String,
    pub qr: Qr,
}

impl Key {
    fn of(made: AuthenticatorSecret) -> Result<Self, ApiError> {
        let qr = Qr::of(&made.otpauth_uri).ok_or(ApiError::Malformed)?;
        Ok(Self {
            secret: made.secret,
            qr,
        })
    }
}

/// `secret` in groups of four, easier to type.
pub(super) fn grouped(secret: &str) -> String {
    let letters: Vec<_> = secret.chars().collect();
    let groups: Vec<_> = letters.chunks(4).map(String::from_iter).collect();
    groups.join(" ")
}

#[derive(Clone, PartialEq)]
pub(super) enum Step {
    /// A signed-in reader proves the password first.
    Password,
    Loading,
    Failed(String),
    Scan(Key),
    Codes(Vec<String>),
}

#[derive(Clone, Copy, PartialEq)]
pub(super) struct Flow {
    /// The sign-in that asks for it; `None` for a signed-in reader.
    challenge: CopyValue<Option<Challenge>>,
    pub step: Signal<Step>,
    pub password: Signal<String>,
    pub code: Signal<String>,
    pub busy: Signal<bool>,
    pub problem: Signal<String>,
    words: Words,
}

pub(super) fn use_flow(challenge: Option<Challenge>) -> Flow {
    let words = use_words();
    use_hook(|| Flow {
        step: Signal::new(if challenge.is_some() {
            Step::Loading
        } else {
            Step::Password
        }),
        challenge: CopyValue::new(challenge),
        password: Signal::new(String::new()),
        code: Signal::new(String::new()),
        busy: Signal::new(false),
        problem: Signal::new(String::new()),
        words,
    })
}

impl Flow {
    pub fn is_signing_in(self) -> bool {
        self.challenge.peek().is_some()
    }

    async fn new_key(self) -> Result<Key, ApiError> {
        let (challenge, password) = (self.challenge.peek().clone(), self.password.peek().clone());
        let proof = match &challenge {
            Some(challenge) => Proof::SigningIn(challenge),
            None => Proof::Password(&password),
        };
        let made = consume_context::<Api>().begin_authenticator(proof).await?;
        Key::of(made)
    }

    /// Asks for a secret with the sign-in's challenge.
    pub async fn load(mut self) {
        self.step.set(Step::Loading);
        let step = match self.new_key().await {
            Ok(key) => Step::Scan(key),
            Err(error) => Step::Failed(self.words.error(&error)),
        };
        self.step.set(step);
    }

    /// Asks for a secret with the password typed; a refusal keeps this step.
    pub fn send_password(mut self) {
        if *self.busy.peek() {
            return;
        }
        if self.password.peek().is_empty() {
            self.problem
                .set(self.words.tr("Enter your current password").to_owned());
            return;
        }
        self.start();
        spawn(async move {
            let key = self.new_key().await;
            self.busy.set(false);
            match key {
                Ok(key) => {
                    self.password.set(String::new()); // used: not kept
                    self.step.set(Step::Scan(key));
                }
                Err(error) => self.refused(&error),
            }
        });
    }

    /// Sends the first code; the right one turns the authenticator on. A signed-in reader's recovery codes come also after
    /// leaving Security, which then opens again; who leaves a sign-in is signed out, as nobody saw the codes.
    pub fn confirm(mut self) {
        let code = typed::code(&self.code.peek());
        if *self.busy.peek() {
            return;
        }
        if code.is_empty() {
            self.problem.set(self.words.tr("Enter the code").to_owned());
            return;
        }
        self.start();
        let challenge = self.challenge.peek().clone();
        let (api, fresh) = (consume_context::<Api>(), fresh());
        let signing_in = challenge.is_some();
        let work = async move {
            let codes = api.confirm_authenticator(challenge.as_ref(), &code).await?;
            if challenge.is_none() {
                // the server asks for its codes from now on, wherever the reader goes before saving these
                amend(|user| user.authenticator_enabled = true);
                fresh.show(codes.clone());
            }
            Ok(codes)
        };
        let answer = outlive_or(work, move |codes| {
            if signing_in {
                unheard(&codes);
            }
        });
        spawn(async move {
            let Some(codes) = answer.await else { return };
            self.busy.set(false);
            match codes {
                Ok(codes) => self.step.set(Step::Codes(codes)),
                Err(error) => self.refused(&error),
            }
        });
    }

    fn start(mut self) {
        self.busy.set(true);
        self.problem.set(String::new());
    }

    fn refused(mut self, error: &ApiError) {
        // during a sign-in there is no session to end: its challenge is over, and the server says so
        if !self.is_signing_in() && ended(error) {
            return;
        }
        self.problem.set(self.words.error(error));
        type_again();
    }
}

/// The sign-in was left before its recovery codes came.
fn unheard(codes: &Result<Vec<String>, ApiError>) {
    if codes.is_ok() {
        end_half_session();
    }
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_model_api::{AuthenticatorSecret, User};
    use renar_platform_api::{Api, ApiError};
    use renar_platform_settings::Settings;
    use renar_ui_shared::Account;
    use renar_ui_shared::testing::{live, serve, use_app, use_app_on};

    use super::{Flow, Key, grouped, unheard, use_flow};

    #[component]
    fn SettingUp(server: String) -> Element {
        use_app_on(&server);
        use_context_provider(Settings::default);
        let flow = use_flow(None);
        use_context_provider(|| flow);
        rsx! {}
    }

    /// Changing the password had no field for the code until "I saved them" was pressed, and the server refused it.
    #[tokio::test]
    async fn the_account_has_its_authenticator_as_soon_as_the_first_code_is_right() {
        let server = serve(|asked| {
            assert_eq!(asked, "POST /auth/authenticator/confirm");
            (200, r#"{"recovery_codes": ["one", "two"]}"#.into())
        });
        let mut dom = VirtualDom::new_with_props(SettingUp, SettingUpProps { server });
        dom.rebuild_in_place();
        dom.in_scope(ScopeId::APP, || {
            consume_context::<Account>().set(Some(User::default()));
            let mut flow = consume_context::<Flow>();
            flow.code.set("123 456".to_owned());
            flow.confirm();
        });
        let codes = |dom: &VirtualDom| dom.in_scope(ScopeId::APP, || crate::fresh().codes());
        live(&mut dom, |dom| codes(dom).is_some()).await;
        let user = dom.in_scope(ScopeId::APP, || consume_context::<Account>().now());
        assert!(user.is_some_and(|user| user.authenticator_enabled));
    }

    /// Whether somebody is still signed in after `codes` came to a sign-in that was left.
    fn stays(codes: &Result<Vec<String>, ApiError>) -> bool {
        fn app() -> Element {
            use_app();
            rsx! {}
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        dom.in_scope(ScopeId::APP, || {
            unheard(codes);
            consume_context::<Api>().has_session()
        })
    }

    #[test]
    fn codes_nobody_saw_leave_nobody_signed_in() {
        assert!(!stays(&Ok(vec!["code".to_owned()])));
        assert!(stays(&Err(ApiError::Malformed)));
    }

    #[test]
    fn a_key_is_shown_in_groups_of_four() {
        assert_eq!(grouped("ABCDEFGHIJ"), "ABCD EFGH IJ");
        assert_eq!(grouped("ABCD"), "ABCD");
        assert_eq!(grouped(""), "");
    }

    #[test]
    fn a_secret_no_code_can_hold_is_a_failure_with_words() {
        let made = |uri: String| AuthenticatorSecret {
            secret: "ABCD".into(),
            otpauth_uri: uri,
        };
        assert!(Key::of(made("otpauth://totp/Renar".into())).is_ok());
        assert_eq!(Key::of(made("x".repeat(5000))), Err(ApiError::Malformed));
    }
}
