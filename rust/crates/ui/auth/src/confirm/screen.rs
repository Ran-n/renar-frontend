/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:08.117154
+ Revised: 	2026/12/28 08:18:32.051829
*/

//! The confirmation screen as it is drawn.

use std::time::Duration;

use dioxus::prelude::*;
use renar_model_i18n::{Lang, fill};
use renar_ui_shared::{
    Card, Confirming, Field, Holds, IconButton, MARK, Nav, Problem, Submit, Symbol, Tone, Why,
    Words, use_words,
};

use super::actions::{Flow, use_flow};
use super::edit::EditEmail;
use super::stamp::now;
use crate::account::leave;

/// The server's rules for an address nobody confirmed: days to sign in without it, and until the account is deleted.
const GRACE_DAYS: &str = "7";
const CLEANUP_DAYS: &str = "14";

/// Asks for the code sent to the account's address. `who` says whose, and why it is asked.
#[component]
pub fn ConfirmEmailScreen(who: Confirming) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let flow = use_flow(who.clone());
    let back = if who.why.has_session() {
        "Back"
    } else {
        "Back to login"
    };
    rsx! {
        main { class: "screen signed-out", div { class: "form",
            div { dangerous_inner_html: MARK }
            h1 { {words.tr("Confirm your email")} }
            Card { symbol: if who.why == Why::Refused { Symbol::Warning } else { Symbol::Info },
                tone: if who.why == Why::Refused { Tone::Warning } else { Tone::Info },
                span { {reason(&who, words)} }
            }
            if who.why.has_session() {
                button { class: "text", r#type: "button", onclick: move |_| leave(),
                    {fill(words.tr("Not {username}? Sign out"), &[("username", &who.username)])}
                }
            }
            SentTo { flow }
            Entry { flow }
            IconButton { symbol: Symbol::Back, label: back, onclick: move |_| nav.back() }
            if (flow.editing)() {
                EditEmail { flow }
            }
        } }
    }
}

/// Why the screen is open, and what happens to an account that never confirms.
fn reason(who: &Confirming, words: Words) -> String {
    let days = [("days", GRACE_DAYS), ("cleanup_days", CLEANUP_DAYS)];
    match (who.why, &who.pending) {
        (Why::SignedUp, _) => fill(words.tr("Your account has been created and you can already log in, but you have {days} days to confirm your email. After that you won't be able to log in until you confirm, and an unconfirmed account is deleted after {cleanup_days} days."), &days),
        (Why::Refused, _) => fill(words.tr("Your account exists, but the {days}-day grace period to confirm your email has passed, so you can't log in until you confirm it. Unconfirmed accounts are deleted after {cleanup_days} days."), &days),
        // a confirmed account that changes its address has no deadline
        (Why::Reminded, Some(pending)) if who.days_left.is_none() => fill(words.tr("Your email change to {email} isn't confirmed yet. Until then you keep using your current one."), &[("email", pending)]),
        (Why::Reminded, _) => remaining(who.days_left, words.lang()),
        (Why::Offered, _) => words.tr("Your email doesn't have to be confirmed. You can verify it here anytime, but there's no obligation to.").to_owned(),
    }
}

/// How long an account that isn't confirmed can still sign in. The server counts the days begun, so 1 is
/// less than a whole one; at 0 it refuses a new sign-in,
/// though the session that is open goes on.
fn remaining(days: Option<i32>, lang: Lang) -> String {
    let text = match days {
        Some(..=0) => lang.tr("The time to confirm your email is over: if you sign out, you can't log in again until you confirm it. Unconfirmed accounts are deleted after {cleanup_days} days."),
        Some(1) => lang.tr("You have less than a day left to confirm your email, or you won't be able to log in. Unconfirmed accounts are deleted after {cleanup_days} days."),
        _ => lang.tr("You have {days} days left to confirm your email, or you won't be able to log in. Unconfirmed accounts are deleted after {cleanup_days} days."),
    };
    let days = days.map_or_else(|| GRACE_DAYS.to_owned(), |days| days.to_string());
    fill(
        text,
        &[("days", days.as_str()), ("cleanup_days", CLEANUP_DAYS)],
    )
}

/// The address the code went to: a wrong one is worth a second look.
#[component]
fn SentTo(flow: Flow) -> Element {
    let words = use_words();
    let who = flow.who.read();
    let target = flow.target.read();
    // a change is edited in the profile, and so is an address that counts as confirmed: the server refuses both here
    let can_edit = who.pending.is_none() && !target.second && who.why != Why::Offered;
    rsx! {
        p { class: "sent-to",
            if let Some(address) = target.address() {
                {before(words.tr("We sent a code to {email}"))}
                b { {address} }
                {after(words.tr("We sent a code to {email}"))}
            } else if target.second {
                {words.tr("Now check your new email address for another code.")}
            } else {
                {words.tr("We sent a confirmation code to your email.")}
            }
        }
        if can_edit {
            button { class: "text", r#type: "button", disabled: (flow.busy)(), onclick: move |_| flow.edit(),
                {words.tr("Wrong email? Edit")}
            }
        }
    }
}

fn before(sentence: &str) -> &str {
    sentence.split("{email}").next().unwrap_or_default()
}

fn after(sentence: &str) -> &str {
    sentence.split("{email}").nth(1).unwrap_or_default()
}

/// The code's field while one can be entered, and the way to another.
#[component]
fn Entry(flow: Flow) -> Element {
    let mut clock = use_signal(now);
    use_future(move || async move {
        loop {
            tokio::time::sleep(Duration::from_secs(1)).await;
            clock.set(now());
        }
    });
    let live = use_memo(move || flow.waiting.read().is_live(clock()));
    let pause = use_memo(move || flow.waiting.read().pause(clock()));
    rsx! {
        // a code being checked keeps its field, and the work that waits for the answer, past its time
        if live() || (flow.busy)() && flow.waiting.peek().sent.is_some() && !flow.waiting.peek().spent {
            EnterCode { flow }
            Resend { flow, pause: pause() }
        } else {
            AskForCode { flow, pause: pause() }
        }
    }
}

#[component]
fn EnterCode(flow: Flow) -> Element {
    let words = use_words();
    let filled = flow.typed.read().len().min(6) * 100 / 6;
    rsx! {
        form { novalidate: true,
            onsubmit: move |event| {
                event.prevent_default();
                flow.confirm();
            },
            // only a list's items are built anew when their key changes, which is what empties a field
            for round in [(flow.round)()] {
                Field { key: "{round}", label: "6-digit code", value: flow.typed, holds: Holds::Digits,
                    onedit: move |_| flow.clear_problem(), first: true, disabled: (flow.busy)(),
                }
            }
            div { class: "line", i { style: "width: {filled}%" } }
            Problem { text: (flow.problem)() }
            Submit { symbol: Symbol::Check, label: words.tr("Confirm"), busy: (flow.busy)() }
        }
    }
}

#[component]
fn Resend(flow: Flow, pause: u64) -> Element {
    let words = use_words();
    let seconds = pause.to_string();
    rsx! {
        button { class: "text", r#type: "button", disabled: pause > 0 || (flow.busy)(), onclick: move |_| flow.resend(),
            if pause > 0 {
                {fill(words.tr("Resend code ({seconds}s)"), &[("seconds", &seconds)])}
            } else {
                {words.tr("Resend code")}
            }
        }
    }
}

/// No code can work now, so the main button sends one.
#[component]
fn AskForCode(flow: Flow, pause: u64) -> Element {
    let words = use_words();
    let known = flow.waiting.read().sent.is_some();
    let seconds = pause.to_string();
    let label = if pause > 0 {
        fill(
            words.tr("Wait {seconds}s to resend"),
            &[("seconds", &seconds)],
        )
    } else {
        words.tr("Send code").to_owned()
    };
    rsx! {
        if known {
            Card { symbol: Symbol::Warning, tone: Tone::Warning,
                span { {words.tr("This code is no longer valid. Send a new one below.")} }
            }
        } else {
            Card { symbol: Symbol::Unread, tone: Tone::Info,
                span { {words.tr("Request a new code below to confirm your email.")} }
            }
        }
        form { novalidate: true,
            onsubmit: move |event| {
                event.prevent_default();
                flow.resend();
            },
            Problem { text: (flow.problem)() }
            Submit { symbol: Symbol::Send, label: label.clone(), busy: (flow.busy)(), ready: pause == 0 }
            if pause > 0 {
                p { class: "dim", {label} }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_last_day_and_the_days_after_it_have_words_of_their_own() {
        for lang in Lang::ALL {
            let [many, last, over] = [3, 1, 0].map(|days| remaining(Some(days), lang));
            assert!(many.contains('3') && many.contains(CLEANUP_DAYS), "{many}");
            for text in [&last, &over] {
                assert!(text.contains(CLEANUP_DAYS), "{text}");
                let rest = text.replace(CLEANUP_DAYS, "");
                assert!(!rest.contains(['0', '1', '{']), "{text}");
            }
            assert_ne!(last, over);
            assert_eq!(remaining(Some(-2), lang), over);
        }
        assert!(remaining(None, Lang::English).starts_with("You have 7 days left"));
    }
}
