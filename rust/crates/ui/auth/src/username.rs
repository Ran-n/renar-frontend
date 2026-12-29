/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:09.542782
+ Revised: 	2026/12/29 20:30:01.833794
*/

//! The line under the username of a new account: whether the name is free, asked while it is typed. It never blocks
//! signing up, which checks the name again. The address is never checked, so nobody can find out who has an account.

use std::time::Duration;

use dioxus::core::Task;
use dioxus::prelude::*;
use renar_model_api::{NameProblem, UsernameAvailability};
use renar_model_i18n::server_text;
use renar_platform_api::Api;
use renar_ui_shared::{Icon, Symbol, Words, use_words};

/// The pause in typing it waits for.
const PAUSE: Duration = Duration::from_millis(500);
const SHORTEST: usize = 3;

#[derive(Debug, Clone, PartialEq, Eq, Default)]
enum Verdict {
    #[default]
    Nothing,
    Checking,
    Free,
    Refused(String),
}

/// The check of one field.
#[derive(Clone, Copy, PartialEq)]
pub struct NameCheck {
    verdict: Signal<Verdict>,
    asking: Signal<Option<Task>>,
    words: Words,
}

pub fn use_name_check() -> NameCheck {
    NameCheck {
        verdict: use_signal(Verdict::default),
        asking: use_signal(|| None),
        words: use_words(),
    }
}

impl NameCheck {
    /// The field now holds `typed`: an earlier question is dropped with its answer.
    pub fn typed(mut self, typed: &str) {
        if let Some(earlier) = self.asking.write().take() {
            earlier.cancel();
        }
        self.verdict.set(Verdict::Nothing);
        let name = typed.trim().to_owned();
        if name.chars().count() < SHORTEST {
            return;
        }
        let asking = spawn(async move {
            renar_platform_time::sleep(PAUSE).await;
            self.verdict.set(Verdict::Checking);
            let answer = consume_context::<Api>().username_available(&name).await;
            let answer =
                answer.inspect_err(|error| tracing::warn!(%error, "could not check a username"));
            let verdict = answer.map_or(Verdict::Nothing, |answer| self.read(&answer));
            self.verdict.set(verdict);
        });
        self.asking.set(Some(asking));
    }

    fn read(self, answer: &UsernameAvailability) -> Verdict {
        if answer.available {
            return Verdict::Free;
        }
        if answer.reason == Some(NameProblem::Taken) {
            return Verdict::Refused(self.words.tr("Taken").to_owned());
        }
        let message = answer.message.as_deref().unwrap_or_default();
        let known = server_text(message, self.words.lang());
        if known.is_none() {
            tracing::warn!("the app has no words for why a username can't be had");
        }
        known.map_or(Verdict::Nothing, Verdict::Refused)
    }
}

/// What the check found.
#[component]
pub fn NameVerdict(check: NameCheck) -> Element {
    let words = use_words();
    rsx! {
        div { role: "status",
            match (check.verdict)() {
                Verdict::Nothing => rsx! {},
                Verdict::Checking => rsx! { p { class: "under-field", {words.tr("Checking…")} } },
                Verdict::Free => rsx! {
                    p { class: "under-field right", Icon { symbol: Symbol::Check, size: 16 } {words.tr("Available")} }
                },
                Verdict::Refused(why) => rsx! { p { class: "under-field wrong", {why} } },
            }
        }
    }
}
