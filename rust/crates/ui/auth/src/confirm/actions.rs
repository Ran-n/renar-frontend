/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:07.898799
+ Revised: 	2026/12/29 10:17:06.454365
*/

//! What the confirmation screen does: enter a code, ask for another, sign in once the address is confirmed.

use dioxus::core::current_scope_id;
use dioxus::prelude::*;
use renar_platform_api::{Api, ApiError, Credentials};
use renar_platform_settings::Settings;
use renar_ui_shared::{Confirming, Nav, Screen, Toasts, Words, outlive_or, spawn_in, use_words};

use super::Target;
use super::left::{Left, read_again};
use super::stamp::{self, Waiting};
use crate::account::{ended, go_in, refresh};
use crate::draft::draft;

/// The server's words for a code that no try can use any more.
const SPENT: [&str; 2] = ["too many attempts", "no confirmation is pending"];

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
    /// The code was accepted: what is left is to sign in.
    accepted: Signal<bool>,
    pub problem: Signal<String>,
    pub editing: Signal<bool>,
    /// A corrected address is on its way, also once its dialog is closed.
    pub correcting: Signal<bool>,
    /// Why it wasn't taken.
    pub not_corrected: Signal<String>,
    /// The account has an authenticator, so correcting the address needs its code too.
    pub asks_code: Signal<bool>,
    /// The screen, which stays when its dialog closes.
    scope: ScopeId,
    words: Words,
}

pub(super) fn use_flow(who: Confirming) -> Flow {
    let words = use_words();
    use_hook(|| {
        let target = Target::new(&who);
        let sent = target.sent_at(stamp::last(&consume_context::<Settings>()).as_ref());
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
            correcting: Signal::new(false),
            not_corrected: Signal::new(String::new()),
            asks_code: Signal::new(false),
            scope: current_scope_id(),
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

    /// Opens the dialog that corrects the address.
    pub fn edit(mut self) {
        self.not_corrected.set(String::new());
        self.editing.set(true);
    }

    /// Runs `work` for as long as the screen is there.
    pub fn run(self, work: impl Future<Output = ()> + 'static) {
        spawn_in(self.scope, work);
    }

    /// Runs `work` to its end; `unheard` takes an answer that comes when the screen has closed.
    pub async fn lasting<T: 'static>(
        self,
        work: impl Future<Output = Result<T, ApiError>> + 'static,
        unheard: fn(Left, Result<T, ApiError>),
    ) -> Result<T, ApiError> {
        let left = Left {
            target: self.target.peek().clone(),
            by_session: self.by_session(),
        };
        let answer = outlive_or(work, move |answer| unheard(left, answer)).await;
        answer.unwrap_or(Err(ApiError::SessionOver))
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
        self.run(async move {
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
                if !*self.accepted.peek() {
                    self.send(&code).await?;
                    self.accepted.set(true);
                }
                self.go_on().await
            },
            Self::refused,
        );
    }

    /// Has the server take `code`.
    async fn send(self, code: &str) -> Result<(), ApiError> {
        let (api, settings) = (consume_context::<Api>(), consume_context::<Settings>());
        let (login, code) = (self.login(), code.to_owned());
        let asking = async move { api.confirm_email(credentials(login.as_ref()), &code).await };
        self.lasting(asking, Left::confirmed).await?;
        stamp::forget(&settings);
        Ok(())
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
                draft().forget();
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
                let asking =
                    async move { api.resend_confirmation(credentials(login.as_ref())).await };
                self.lasting(asking, Left::resent).await?;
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
        if matches!(error, ApiError::Refused { status: 409, .. }) {
            self.called_off(error);
        } else if !(self.by_session() && ended(error)) {
            consume_context::<Toasts>().complain(self.words.error(error));
        }
    }

    /// Somebody else got the new address meanwhile, which ends the change: there is no code to wait for any more.
    fn called_off(self, error: &ApiError) {
        stamp::forget(&consume_context::<Settings>());
        consume_context::<Toasts>().complain(self.words.error(error));
        self.run(async {
            read_again().await;
            consume_context::<Nav>().back();
        });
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
        if status == 409 {
            return self.called_off(error);
        }
        if spent {
            stamp::forget(&consume_context::<Settings>()); // no code is left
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
