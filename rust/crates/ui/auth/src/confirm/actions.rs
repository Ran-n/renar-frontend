/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:07.898799
+ Revised: 	2026/12/25 02:17:07.898799
*/

//! What the confirmation screen does: enter a code, ask for another, sign in once the address is confirmed.

use dioxus::prelude::*;
use renar_platform_api::{Api, ApiError, Credentials};
use renar_platform_settings::Settings;
use renar_ui_shared::{Confirming, Nav, Screen, Toasts, Words, use_words};

use super::Target;
use super::stamp::{self, Waiting};
use crate::account::{ended, go_in, refresh};
use crate::draft::draft;

/// The server's words for a code that no try can use any more.
const SPENT: [&str; 2] = ["too many attempts", "no confirmation is pending"];
/// The answer of a first step: the next code went to the new address.
const NEXT_STEP: &str = "change_pending_new_email";

/// The screen's state.
#[derive(Clone, Copy, PartialEq)]
pub(super) struct Flow {
    pub who: CopyValue<Confirming>,
    pub target: Signal<Target>,
    pub waiting: Signal<Waiting>,
    pub typed: Signal<String>,
    /// Counts the times the code's field was emptied.
    pub round: Signal<u32>,
    pub busy: Signal<bool>,
    /// The last code was accepted: what is left is to sign in.
    accepted: Signal<bool>,
    pub problem: Signal<String>,
    pub editing: Signal<bool>,
    /// The account has an authenticator, so correcting the address needs its code too.
    pub asks_code: Signal<bool>,
    words: Words,
}

pub(super) fn use_flow(who: Confirming) -> Flow {
    let words = use_words();
    use_hook(|| {
        let mut target = Target::new(&who);
        let sent = target.take_up(stamp::last(&consume_context::<Settings>()).as_ref());
        Flow {
            who: CopyValue::new(who),
            target: Signal::new(target),
            waiting: Signal::new(Waiting::since(sent)),
            typed: Signal::new(String::new()),
            round: Signal::new(0),
            busy: Signal::new(false),
            accepted: Signal::new(false),
            problem: Signal::new(String::new()),
            editing: Signal::new(false),
            asks_code: Signal::new(false),
            words,
        }
    })
}

impl Flow {
    /// Whether a signed-in reader confirms, so the session says who it is.
    pub fn by_session(self) -> bool {
        self.who.read().why.has_session()
    }

    /// The username and password, for an account that can't sign in yet.
    pub fn login(self) -> Option<(String, String)> {
        let password = self.who.read().password.clone()?;
        Some((self.target.peek().username.clone(), password.0))
    }

    /// Another try is being typed.
    pub fn clear_problem(mut self) {
        if !self.problem.peek().is_empty() {
            self.problem.set(String::new());
        }
    }

    /// Runs `work` unless something is already on its way: Enter and a press together send one request.
    fn once(
        mut self,
        work: impl Future<Output = Result<(), ApiError>> + 'static,
        refused: fn(Self, &ApiError),
    ) {
        if *self.busy.peek() {
            return;
        }
        self.busy.set(true);
        self.problem.set(String::new());
        spawn(async move {
            let done = work.await;
            self.busy.set(false);
            if let Err(error) = done {
                refused(self, &error);
            }
        });
    }

    /// Sends the code typed.
    pub fn confirm(mut self) {
        let code = self.typed.peek().trim().to_owned();
        if code.len() != 6 || !code.bytes().all(|digit| digit.is_ascii_digit()) {
            self.problem
                .set(self.words.tr("Enter the 6-digit code").to_owned());
            return;
        }
        self.once(
            async move {
                if *self.accepted.peek() || self.accepts(&code).await? {
                    self.accepted.set(true);
                    self.go_on().await?;
                }
                Ok(())
            },
            Self::refused,
        );
    }

    /// Whether `code` was the last one; else the second step has begun.
    async fn accepts(mut self, code: &str) -> Result<bool, ApiError> {
        let (api, settings) = (consume_context::<Api>(), consume_context::<Settings>());
        let login = self.login();
        let answer = api.confirm_email(credentials(login.as_ref()), code).await?;
        if answer.status != NEXT_STEP {
            stamp::forget(&settings);
            return Ok(true);
        }
        self.target.write().second = true;
        self.sent_again();
        let news = self
            .words
            .tr("A new code was sent to your new email address");
        consume_context::<Toasts>().say(news);
        Ok(false)
    }

    /// A code went out just now: wait for that one.
    pub fn sent_again(mut self) {
        let at = self.target.peek().sent(&consume_context::<Settings>());
        self.waiting.set(Waiting::since(Some(at)));
        self.typed.set(String::new());
        *self.round.write() += 1;
        self.problem.set(String::new());
    }

    /// The address is confirmed: a session just goes on, the rest sign in now.
    async fn go_on(self) -> Result<(), ApiError> {
        let (api, nav) = (consume_context::<Api>(), consume_context::<Nav>());
        let Some((username, password)) = self.login() else {
            refresh(&api).await?;
            nav.back();
            return Ok(());
        };
        let who = Credentials {
            username: &username,
            password: &password,
        };
        match api.sign_in(who).await {
            Ok(()) => go_in(&api).await,
            Err(ApiError::Challenged(challenge)) => {
                nav.replace(Screen::Authenticator(challenge));
                Ok(())
            }
            // the address that let the code in is no longer the account's
            Err(error) if error.is_signed_out() && username.contains('@') => {
                let news = self
                    .words
                    .tr("Your email is changed. Log in with the new one.");
                consume_context::<Toasts>().say(news);
                draft().set_name("");
                nav.back();
                Ok(())
            }
            Err(error) => Err(error),
        }
    }

    /// Asks for another code.
    pub fn resend(self) {
        self.once(
            async move {
                let api = consume_context::<Api>();
                let login = self.login();
                api.resend_confirmation(credentials(login.as_ref())).await?;
                self.sent_again();
                let news = self.words.tr("A new code has been sent");
                consume_context::<Toasts>().say(news);
                Ok(())
            },
            Self::not_sent,
        );
    }

    /// Another code wasn't sent: the one there is stays as good as it was.
    fn not_sent(self, error: &ApiError) {
        if !(self.by_session() && ended(error)) {
            consume_context::<Toasts>().complain(self.words.error(error));
        }
    }

    fn refused(mut self, error: &ApiError) {
        if self.by_session() && ended(error) {
            return;
        }
        let (status, detail) = match error {
            ApiError::Refused { status, detail } => (*status, detail.to_lowercase()),
            _ => (0, String::new()),
        };
        let spent = SPENT.iter().any(|words| detail.contains(words));
        if spent || status == 409 {
            // no code is left: the next one goes to the current address again
            stamp::forget(&consume_context::<Settings>());
            self.target.write().second = false;
        }
        if spent || detail.contains("expired") {
            self.waiting.write().spent = true;
        } else {
            self.problem.set(self.words.error(error));
        }
    }
}

/// `login` as the client takes it.
pub(super) fn credentials(login: Option<&(String, String)>) -> Option<Credentials<'_>> {
    login.map(|(username, password)| Credentials { username, password })
}
