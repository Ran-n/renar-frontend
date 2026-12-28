/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:09.293098
+ Revised: 	2026/12/28 16:33:08.654222
*/

//! Making an account.

mod form;

use dioxus::prelude::*;
use renar_platform_api::Look;
use renar_platform_settings::Settings;
use renar_ui_shared::{
    Field, Holds, IconButton, Nav, Problem, Submit, Symbol, Theme, system_is_light, use_words,
};

use crate::consent::Consent;
use crate::frame::{Frame, ServerField};
use crate::human::HumanField;
use crate::username::{NameCheck, NameVerdict, use_name_check};
use form::{SignUp, use_sign_up};

/// The screen that makes an account; a success asks for the code sent to its address.
#[component]
pub fn SignUpScreen() -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let form = use_sign_up();
    let check = use_name_check();
    use_future(move || async move {
        form.load_rules().await;
    });
    // a name brought along is checked once, and again when another server is asked
    use_effect(move || {
        let _ = form.server.address();
        check.typed(&form.username.peek());
    });
    use_drop(move || form.keep());
    // a server that takes nobody can still be changed for another
    let is_closed = !form.rules.read().registration_open && !form.server.is_edited();
    let locked = (form.busy)() || is_closed;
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
    let picked = Theme::is_picked(&use_context::<Settings>());
    let theme = use_context::<Signal<Theme>>();
    let look = use_resource(move || async move {
        let light = if picked {
            theme.read().look().light
        } else {
            system_is_light().await
        };
        if light { Look::Light } else { Look::Dark }
    });
    rsx! {
        if let Some(look) = look() {
            HumanField { look, proof: form.human }
        }
    }
}
