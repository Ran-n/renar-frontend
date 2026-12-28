/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:50:49.216382
+ Revised: 	2026/12/28 05:51:17.874914
*/

//! What the sign-up screen holds, and sending it.

use dioxus::prelude::*;
use renar_model_api::{Registration, RegistrationStatus};
use renar_platform_api::{Api, ApiError, Credentials};
use renar_platform_settings::Settings;
use renar_ui_shared::{
    Confirming, Nav, Password, Screen, Toasts, Why, Words, outlive_or, use_words,
};

use crate::account::go_in;
use crate::confirm::{Target, stamp};
use crate::draft::draft;
use crate::frame::{Server, use_server};
use crate::human::Proof;
use crate::typed::address;

/// What the screen holds.
#[derive(Clone, Copy, PartialEq)]
pub struct SignUp {
    pub username: Signal<String>,
    pub email: Signal<String>,
    pub password: Signal<String>,
    pub invite: Signal<String>,
    /// Where the check that it is a person is.
    pub human: Signal<Proof>,
    /// Counts the checks started.
    pub round: Signal<u32>,
    pub accepted: Signal<bool>,
    pub rules: Signal<RegistrationStatus>,
    pub busy: Signal<bool>,
    pub problem: Signal<String>,
    pub server: Server,
    words: Words,
}

/// Until the server says: open, and with a code to confirm. An account that needed none sees that on the next screen;
/// the other way round it would be stranded.
fn unknown_rules() -> RegistrationStatus {
    RegistrationStatus {
        registration_open: true,
        email_confirmation_enabled: true,
        ..RegistrationStatus::default()
    }
}

/// What a name typed on signing in can be here.
#[derive(Clone, Copy, PartialEq, Eq)]
enum Typed {
    Name,
    Address,
}

/// The name typed on signing in, if it is a `wanted` one.
fn typed_before(wanted: Typed) -> String {
    let name = draft().name.peek().clone();
    let is = if name.contains('@') {
        Typed::Address
    } else {
        Typed::Name
    };
    if is == wanted { name } else { String::new() }
}

/// The address typed here before, or on signing in.
fn first_address() -> String {
    let before = draft().email.peek().clone();
    if before.is_empty() {
        typed_before(Typed::Address)
    } else {
        before
    }
}

/// The form, with what was typed the last time.
pub fn use_sign_up() -> SignUp {
    SignUp {
        username: use_signal(|| typed_before(Typed::Name)),
        email: use_signal(first_address),
        password: use_signal(String::new),
        invite: use_signal(|| draft().invite.peek().clone()),
        human: use_signal(|| Proof::Starting),
        round: use_signal(|| 0),
        accepted: use_signal(|| false),
        rules: use_signal(unknown_rules),
        busy: use_signal(|| false),
        problem: use_signal(String::new),
        server: use_server(),
        words: use_words(),
    }
}

impl SignUp {
    /// Asks who may sign up, and with what.
    pub async fn load_rules(mut self) {
        match consume_context::<Api>().registration_status().await {
            Ok(rules) => {
                if !rules.registration_open {
                    self.complain("Registration is currently closed");
                }
                self.rules.set(rules);
            }
            Err(error) => tracing::warn!(%error, "could not ask for the rules of signing up"),
        }
    }

    fn complain(mut self, line: &'static str) {
        self.problem.set(self.words.lang().tr(line).to_owned());
    }

    /// Whether the server wants the check; the caller is redrawn when it says so.
    pub fn checks_humans(self) -> bool {
        self.rules.read().turnstile_site_key.is_some()
    }

    /// The check's token, if the sign-up needs one, or why it has to wait.
    fn token(self) -> Result<Option<String>, &'static str> {
        if self.rules.peek().turnstile_site_key.is_none() {
            return Ok(None);
        }
        self.human.peek().token()
    }

    /// Keeps what was typed for the next time the screen opens, except the password.
    pub fn keep(self) {
        let mut draft = draft();
        let name = self.username.peek().clone();
        if !name.is_empty() {
            draft.set_name(&name);
        }
        draft.email.set(self.email.peek().clone());
        draft.invite.set(self.invite.peek().clone());
    }

    /// The form as the server wants it, or what is missing.
    fn filled(self) -> Result<Registration, &'static str> {
        let token = self.token();
        let invite = self
            .rules
            .peek()
            .invite_only
            .then(|| self.invite.peek().trim().to_owned());
        let form = Registration {
            username: self.username.peek().trim().to_owned(),
            email: address(&self.email.peek()),
            password: self.password.peek().clone(),
            invite_code: invite.clone(),
            turnstile_token: token.clone().unwrap_or_default(),
            accepts_terms: Some(*self.accepted.peek()),
        };
        let needed = [&form.username, &form.email, &form.password];
        if needed.into_iter().chain(&invite).any(String::is_empty) {
            Err("Fill in all fields")
        } else if let Err(waiting) = token {
            Err(waiting)
        } else if !*self.accepted.peek() {
            Err("Tick the box to accept the Terms and confirm your age")
        } else {
            Ok(form)
        }
    }

    /// Sends the form, once, or says what is missing.
    pub fn submit(mut self) {
        if *self.busy.peek() {
            return;
        }
        let form = match self.filled() {
            Ok(form) => form,
            Err(missing) => return self.complain(missing),
        };
        self.problem.set(String::new());
        if !self.server.apply() {
            return;
        }
        self.busy.set(true);
        spawn(async move {
            let done = self.send(form).await;
            self.busy.set(false);
            if let Err(error) = done {
                self.problem.set(self.words.error(&error));
                // a check is good for one try, whatever its answer
                let next = self.human.peek().again();
                self.human.set(next);
                *self.round.write() += 1;
            }
        });
    }

    /// Makes the account; answers who has to confirm an address, if that is needed.
    async fn register(self, form: Registration) -> Result<Option<Confirming>, ApiError> {
        let api = consume_context::<Api>();
        let confirms = self.rules.peek().email_confirmation_enabled;
        let who = confirms.then(|| just_signed_up(form.clone()));
        let making = async move { api.register(&form).await.map(|_| who) };
        let made = outlive_or(making, unheard).await;
        made.unwrap_or(Err(ApiError::SessionOver))
    }

    async fn send(self, form: Registration) -> Result<(), ApiError> {
        let api = consume_context::<Api>();
        if let Some(who) = self.register(form.clone()).await? {
            Target::new(&who).sent(&consume_context::<Settings>()); // making the account sent its code
            consume_context::<Nav>().replace(Screen::ConfirmEmail(Box::new(who)));
            return Ok(());
        }
        let who = Credentials {
            username: &form.username,
            password: &form.password,
        };
        api.sign_in(who).await?;
        go_in(&api).await
    }
}

/// The reader went back to signing in before the server answered: the account is there all the same.
fn unheard(made: Result<Option<Confirming>, ApiError>) {
    let (words, toasts) = (consume_context::<Words>(), consume_context::<Toasts>());
    match made {
        Ok(who) => {
            if let Some(who) = who {
                Target::new(&who).sent(&consume_context::<Settings>());
            }
            toasts.say(words.tr("Your account has been created. You can log in now."));
        }
        Err(error) => toasts.complain(words.error(&error)),
    }
}

fn just_signed_up(form: Registration) -> Confirming {
    Confirming {
        why: Why::SignedUp,
        username: form.username,
        password: Some(Password(form.password)),
        email: stamp::normal(&form.email),
        pending: None,
        days_left: None,
    }
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_platform_api::ApiError;
    use renar_platform_settings::Settings;
    use renar_ui_shared::testing::use_app;
    use renar_ui_shared::{Confirming, Toasts};

    use super::unheard;

    fn said(made: Result<Option<Confirming>, ApiError>) -> Option<String> {
        fn app() -> Element {
            use_app();
            use_context_provider(Settings::default);
            rsx! {}
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        dom.in_scope(ScopeId::APP, || {
            unheard(made);
            consume_context::<Toasts>().now()
        })
    }

    #[test]
    fn an_account_made_after_going_back_is_told() {
        let made = said(Ok(None)).expect("a word");
        assert!(made.starts_with("Your account has been created"));
        assert!(said(Err(ApiError::Malformed)).is_some_and(|word| word != made));
    }
}
