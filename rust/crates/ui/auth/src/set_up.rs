/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:08.973860
+ Revised: 	2026/12/25 02:17:08.973860
*/

//! Setting up an authenticator, during the sign-in that asks for one or from Security. The server makes a secret, the
//! reader's app takes it as a QR code or as a key, and nothing is on until the first code it shows is right.

mod flow;

use dioxus::prelude::*;
use renar_platform_api::Challenge;
use renar_ui_shared::{Field, Holds, IconButton, Loading, Problem, Symbol, use_words};

use crate::qr::Qr;
use crate::recovery::{RecoveryCodes, copy_and_say};
use flow::{Flow, Key, Step, grouped, use_flow};

/// The whole set-up, up to the recovery codes. `onsaved` runs when the reader says they are saved; `busy` while its work
/// is under way. During a sign-in (`challenge`), the right code has also started the session by then.
#[component]
pub fn SetUp(
    challenge: Option<Challenge>,
    #[props(default)] busy: bool,
    onsaved: EventHandler,
) -> Element {
    let flow = use_flow(challenge);
    let words = use_words();
    use_future(move || async move {
        if flow.is_signing_in() {
            flow.load().await;
        }
    });
    let step = flow.step.read().clone();
    match step {
        Step::Password => rsx! { AskPassword { flow } },
        Step::Loading => rsx! { Loading {} },
        Step::Failed(why) => rsx! {
            div { class: "auth-steps",
                Problem { text: why }
                button { class: "tonal", r#type: "button",
                    onclick: move |_| { spawn(flow.load()); },
                    {words.tr("Try again")}
                }
            }
        },
        Step::Scan(key) => rsx! { Scan { flow, secret: key } },
        Step::Codes(codes) => rsx! { RecoveryCodes { codes, busy, onsaved } },
    }
}

#[component]
fn AskPassword(flow: Flow) -> Element {
    let words = use_words();
    let busy = (flow.busy)();
    rsx! {
        form { class: "auth-steps", novalidate: true,
            onsubmit: move |event| {
                event.prevent_default();
                flow.send_password();
            },
            p { {words.tr("Enter your password to set up an authenticator.")} }
            div { class: "auth-again",
                Field { label: "Current password", value: flow.password, holds: Holds::Password, first: true }
            }
            Problem { text: (flow.problem)() }
            button { class: "auth-filled", r#type: "submit", disabled: busy, aria_busy: busy, {words.tr("Next")} }
        }
    }
}

/// The secret to scan or type, and the first code.
#[component]
fn Scan(flow: Flow, secret: Key) -> Element {
    let words = use_words();
    let busy = (flow.busy)();
    let Key { secret, qr } = secret;
    let shown = grouped(&secret);
    rsx! {
        form { class: "auth-steps", novalidate: true,
            onsubmit: move |event| {
                event.prevent_default();
                flow.confirm();
            },
            p {
                {words.tr("Scan this QR code with your authenticator app, or type the key into it, then enter the 6-digit code it shows.")}
            }
            Square { qr }
            div { class: "auth-key",
                code { {shown} }
                IconButton { symbol: Symbol::Copy, label: "Copy",
                    onclick: move |_| copy_and_say(secret.clone(), words),
                }
            }
            div { class: "auth-again",
                Field { label: "Code", value: flow.code, holds: Holds::Code }
            }
            Problem { text: (flow.problem)() }
            button { class: "auth-filled", r#type: "submit", disabled: busy, aria_busy: busy, {words.tr("Turn on")} }
        }
    }
}

/// The code, black on white in every theme, so that every scanner reads it. A screen reader skips it: the key says the
/// same.
#[component]
fn Square(qr: Qr) -> Element {
    let side = qr.side;
    rsx! {
        div { class: "auth-qr", aria_hidden: "true",
            svg { view_box: "0 0 {side} {side}", width: 200, height: 200, shape_rendering: "crispEdges",
                path { d: qr.path, fill: "#000" }
            }
        }
    }
}
