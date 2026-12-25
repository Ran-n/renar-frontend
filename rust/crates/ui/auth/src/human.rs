/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:56:32.713683
+ Revised: 	2026/12/25 02:17:12.202125
*/

//! The "are you a person" check, in a frame like the fields around it.

use std::time::Duration;

use dioxus::prelude::*;
use renar_platform_api::{Api, HumanCheck, Look};
use renar_ui_shared::use_words;

const POLL: Duration = Duration::from_millis(1600);
/// Tries before giving up: five minutes.
const TRIES: u32 = 188;

#[derive(Clone, PartialEq)]
enum State {
    Starting,
    Open(HumanCheck),
    Solved(HumanCheck),
    Failed(&'static str),
}

/// Shows the check and hands its token to `onsolved`. A token works for one sign-up: a new `key` starts a new check.
#[component]
pub fn HumanField(look: Look, onsolved: EventHandler<String>) -> Element {
    let api = use_context::<Api>();
    let words = use_words();
    let server = api.address();
    let mut state = use_signal(|| State::Starting);
    let mut run = use_future(move || {
        let api = api.clone();
        async move {
            state.set(State::Starting);
            match api.start_human_check().await {
                Ok(check) => {
                    state.set(State::Open(check.clone()));
                    match wait(&api, &check).await {
                        Some(token) => {
                            state.set(State::Solved(check));
                            onsolved.call(token);
                        }
                        None => state.set(State::Failed("The verification took too long")),
                    }
                }
                Err(error) => {
                    tracing::warn!(%error, "could not start the check");
                    state.set(State::Failed("Cannot reach server"));
                }
            }
        }
    });
    let (check, line) = match state() {
        State::Starting => (None, "Verifying you're human…"),
        State::Open(check) => (Some(check), "Verifying you're human…"),
        State::Solved(check) => (Some(check), "Verified — you're human"),
        State::Failed(why) => (None, why),
    };
    let failed = matches!(state(), State::Failed(_));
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

/// Asks until the check is solved. One lost request doesn't end it: the next can still bring the token.
async fn wait(api: &Api, check: &HumanCheck) -> Option<String> {
    for _ in 0..TRIES {
        match api.human_token(check).await {
            Ok(Some(token)) => return Some(token),
            Ok(None) => {}
            Err(error) => tracing::warn!(%error, "could not ask whether the check is solved"),
        }
        tokio::time::sleep(POLL).await;
    }
    None
}
