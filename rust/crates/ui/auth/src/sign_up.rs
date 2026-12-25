/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:09.293098
+ Revised: 	2026/12/25 02:50:49.993197
*/

//! Making an account.

use dioxus::prelude::*;
use renar_model_api::{Registration, RegistrationStatus};
use renar_platform_api::{Api, ApiError, Credentials, Look};
use renar_platform_settings::Settings;
use renar_ui_shared::{
    Confirming, Field, Holds, IconButton, Nav, Password, Problem, Screen, Submit, Symbol, Why,
    Words, system_is_light, use_words,
};

use crate::HumanField;
use crate::account::go_in;
use crate::confirm::{Target, stamp};
use crate::consent::Consent;
use crate::draft::draft;
use crate::frame::{Frame, Server, ServerField, use_server};
use crate::typed::address;
use crate::username::{NameCheck, NameVerdict, use_name_check};

#[derive(Clone, Copy, PartialEq)]
struct SignUp {
    username: Signal<String>,
    email: Signal<String>,
    password: Signal<String>,
    invite: Signal<String>,
    /// The solved check's token, good for one try.
    human: Signal<Option<String>>,
    /// Counts the checks started.
    round: Signal<u32>,
    accepted: Signal<bool>,
    rules: Signal<RegistrationStatus>,
    busy: Signal<bool>,
    problem: Signal<String>,
    server: Server,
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

fn use_sign_up() -> SignUp {
    SignUp {
        username: use_signal(|| typed_before(Typed::Name)),
        email: use_signal(|| typed_before(Typed::Address)),
        password: use_signal(String::new),
        invite: use_signal(String::new),
        human: use_signal(|| None),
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
    async fn load_rules(mut self) {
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

    fn checks_humans(self) -> bool {
        self.rules.read().turnstile_site_key.is_some()
    }

    /// The form as the server wants it, or what is missing.
    fn filled(self) -> Result<Registration, &'static str> {
        let (rules, human) = (self.rules.peek(), self.human.peek().clone());
        let invite = rules
            .invite_only
            .then(|| self.invite.peek().trim().to_owned());
        let form = Registration {
            username: self.username.peek().trim().to_owned(),
            email: address(&self.email.peek()),
            password: self.password.peek().clone(),
            invite_code: invite.clone(),
            turnstile_token: human.clone(),
            accepts_terms: Some(*self.accepted.peek()),
        };
        let needed = [&form.username, &form.email, &form.password];
        if needed.into_iter().chain(&invite).any(String::is_empty) {
            Err("Fill in all fields")
        } else if rules.turnstile_site_key.is_some() && human.is_none() {
            Err("Verification not complete — try again")
        } else if !*self.accepted.peek() {
            Err("Tick the box to accept the Terms and confirm your age")
        } else {
            Ok(form)
        }
    }

    fn submit(mut self) {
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
                self.human.set(None);
                *self.round.write() += 1;
            }
        });
    }

    async fn send(self, form: Registration) -> Result<(), ApiError> {
        let api = consume_context::<Api>();
        api.register(&form).await?;
        if self.rules.peek().email_confirmation_enabled {
            let who = just_signed_up(form);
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

/// The screen that makes an account; a success asks for the code sent to its address.
#[component]
pub fn SignUpScreen() -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let form = use_sign_up();
    let check = use_name_check();
    use_future(move || form.load_rules());
    use_hook(|| check.typed(&form.username.peek())); // a name brought along is checked once
    use_drop(move || {
        let name = form.username.peek().clone();
        if !name.is_empty() {
            draft().set_name(&name);
        }
    });
    let locked = (form.busy)() || !form.rules.read().registration_open;
    rsx! {
        Frame { server: form.server,
            h2 { {words.tr("Create account")} }
            form { novalidate: true,
                onsubmit: move |event| {
                    event.prevent_default();
                    form.submit();
                },
                Fields { form, check, locked }
                ServerField { server: form.server }
                if form.checks_humans() {
                    // only a list's items are built anew when their key changes
                    for round in [(form.round)()] {
                        Human { key: "{round}", form }
                    }
                }
                Consent { ticked: form.accepted, disabled: locked }
                Problem { text: (form.problem)() }
                Submit { symbol: Symbol::Register, label: words.tr("Register"), busy: (form.busy)(),
                    ready: !locked && (form.accepted)(),
                }
            }
            IconButton { symbol: Symbol::Back, label: "Back to login", onclick: move |_| nav.back() }
        }
    }
}

#[component]
fn Fields(form: SignUp, check: NameCheck, locked: bool) -> Element {
    rsx! {
        Field { label: "Username", value: form.username, holds: Holds::Username, disabled: locked, first: true,
            onedit: move |typed: String| check.typed(&typed),
        }
        NameVerdict { check }
        Field { label: "Email", value: form.email, holds: Holds::Email, disabled: locked }
        Field { label: "Password (min 8 chars)", value: form.password, holds: Holds::NewPassword, disabled: locked }
        if form.rules.read().invite_only {
            Field { label: "Invite code", value: form.invite, disabled: locked }
        }
    }
}

/// The check that it is a person, in the look of the screen around it.
#[component]
fn Human(form: SignUp) -> Element {
    let look = use_resource(|| async {
        if system_is_light().await {
            Look::Light
        } else {
            Look::Dark
        }
    });
    let mut human = form.human;
    rsx! {
        if let Some(look) = look() {
            HumanField { look, onsolved: move |token| human.set(Some(token)) }
        }
    }
}
