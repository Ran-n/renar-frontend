/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:56:32.713683
+ Revised: 	2026/12/29 20:30:01.701765
*/

//! The "are you a person" check, in a frame like the fields around it.

use std::time::Duration;

use dioxus::prelude::*;
use renar_platform_api::{Api, HumanCheck, Look};
use renar_ui_shared::use_words;

const POLL: Duration = Duration::from_millis(1600);
/// Tries before giving up: five minutes.
const TRIES: u32 = 188;

/// Where the check is, for the form around it. A token is good for one sign-up.
#[derive(Clone, PartialEq, Eq)]
pub enum Proof {
    /// It is being asked for, and nothing is shown yet.
    Starting,
    /// It never started: the sign-up goes without it and the server decides, as a server that can't start it would
    /// otherwise keep everybody out.
    Skipped,
    /// It is on screen, and the sign-up waits for it.
    Asked,
    /// The token that shows it was solved.
    Solved(String),
}

impl Proof {
    /// The token to sign up with, if any, or why the sign-up has to wait.
    pub fn token(&self) -> Result<Option<String>, &'static str> {
        match self {
            Self::Solved(token) => Ok(Some(token.clone())),
            Self::Skipped => Ok(None),
            Self::Starting | Self::Asked => Err("Verification not complete. Try again"),
        }
    }

    /// Where the next check begins. One that was on screen stays there.
    pub const fn again(&self) -> Self {
        match self {
            Self::Starting | Self::Skipped => Self::Starting,
            Self::Asked | Self::Solved(_) => Self::Asked,
        }
    }

    /// After the check couldn't be started. One that was on screen is still needed, and can be tried again.
    const fn not_started(&self) -> Self {
        match self {
            Self::Starting | Self::Skipped => Self::Skipped,
            Self::Asked | Self::Solved(_) => Self::Asked,
        }
    }

    const fn is_shown(&self) -> bool {
        matches!(self, Self::Asked | Self::Solved(_))
    }
}

#[derive(Clone, PartialEq)]
enum State {
    Starting,
    Open(HumanCheck),
    Solved(HumanCheck),
    Failed(&'static str),
}

impl State {
    /// The check to show, if there is one, and the line under it.
    fn shown(self) -> (Option<HumanCheck>, &'static str) {
        match self {
            Self::Starting => (None, "Verifying you're human…"),
            Self::Open(check) => (Some(check), "Verifying you're human…"),
            Self::Solved(check) => (Some(check), "Verified: you're human"),
            Self::Failed(why) => (None, why),
        }
    }
}

/// Shows the check once it has started and keeps `proof` up to date. A new `key` starts a new check.
#[component]
pub fn HumanField(look: Look, proof: Signal<Proof>) -> Element {
    let api = use_context::<Api>();
    let words = use_words();
    let server = api.address();
    let state = use_signal(|| State::Starting);
    let mut run = use_future(move || {
        let api = api.clone();
        async move { ask(&api, state, proof).await }
    });
    if !proof.read().is_shown() {
        return rsx! {};
    }
    let failed = matches!(*state.read(), State::Failed(_));
    let (check, line) = state().shown();
    rsx! {
        div { class: "human",
            if let Some(check) = check {
                iframe { src: check.page(&server, look), title: words.tr("Human check") }
            }
            if failed {
                button { class: "tonal", r#type: "button", onclick: move |_| run.restart(), {words.tr("Try again")} }
            }
            div { role: "status", {words.tr(line)} }
        }
    }
}

/// Runs one check, from its start to its token.
async fn ask(api: &Api, mut state: Signal<State>, mut proof: Signal<Proof>) {
    state.set(State::Starting);
    let check = match api.start_human_check().await {
        Ok(check) => check,
        Err(error) => {
            tracing::warn!(%error, "could not start the check");
            state.set(State::Failed("Cannot reach server"));
            let next = proof.peek().not_started();
            proof.set(next);
            return;
        }
    };
    state.set(State::Open(check.clone()));
    proof.set(Proof::Asked);
    if let Some(token) = wait(api, &check).await {
        state.set(State::Solved(check));
        proof.set(Proof::Solved(token));
    } else {
        state.set(State::Failed("The verification took too long"));
    }
}

/// Asks until the check is solved. One lost request doesn't end it: the next can still bring the token.
async fn wait(api: &Api, check: &HumanCheck) -> Option<String> {
    for _ in 0..TRIES {
        match api.human_token(check).await {
            Ok(Some(token)) => return Some(token),
            Ok(None) => {}
            Err(error) => tracing::warn!(%error, "could not ask whether the check is solved"),
        }
        renar_platform_time::sleep(POLL).await;
    }
    None
}

#[cfg(test)]
mod tests {
    use super::Proof;

    #[test]
    fn a_check_that_never_started_keeps_nobody_out() {
        let proof = Proof::Starting.not_started();
        assert_eq!(proof.token(), Ok(None));
        assert!(!proof.is_shown());
        assert!(proof.again().token().is_err(), "the next one may start");
    }

    #[test]
    fn a_check_that_was_shown_is_needed_from_then_on() {
        let solved = Proof::Solved("token".into());
        assert_eq!(solved.token(), Ok(Some("token".into())));
        let next = solved.again();
        assert!(next.is_shown() && next.token().is_err());
        assert!(next.not_started().token().is_err());
    }
}
