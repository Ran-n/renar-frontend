/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:31.942109
+ Revised: 	2026/12/28 07:30:14.186274
*/

//! Asking for a list's name.

use dioxus::prelude::*;
use renar_ui_shared::{Dialog, Problem, use_words};

/// The longest name the server takes.
const LONGEST: &str = "100";

/// Asks for a name, starting from `initial`, and hands it to `onsubmit` without the spaces around it. It stays open
/// until its owner stops drawing it, so a name the server refused can be mended. `label` names the dialog, a text to translate.
#[component]
pub fn NameDialog(
    label: &'static str,
    #[props(default)] initial: String,
    busy: bool,
    onsubmit: EventHandler<String>,
    onclose: EventHandler,
) -> Element {
    let words = use_words();
    let start = use_hook(|| initial.clone());
    let mut name = use_signal(|| initial);
    let mut problem = use_signal(|| "");
    let mut submit = move || {
        let wanted = name.peek().trim().to_owned();
        if wanted.is_empty() {
            problem.set(words.tr("Name is required"));
        } else if !busy {
            onsubmit.call(wanted);
        }
    };
    rsx! {
        Dialog {
            title: words.tr(label), onclose,
            actions: rsx! {
                button { class: "text", r#type: "button", onclick: move |_| onclose.call(()), {words.tr("Close")} }
                button { class: "text", r#type: "button", disabled: busy, onclick: move |_| submit(), {words.tr("Save")} }
            },
            form { novalidate: true,
                onsubmit: move |event| {
                    event.prevent_default();
                    submit();
                },
                label { class: "field",
                    span { {words.tr("Name")} }
                    input {
                        r#type: "text", dir: "auto", autocomplete: "off", maxlength: LONGEST, initial_value: start,
                        oninput: move |event| name.set(event.value()),
                        onmounted: move |field| async move {
                            // a field that can't take the cursor still works
                            drop(field.set_focus(true).await);
                        },
                    }
                }
                Problem { text: problem() }
            }
        }
    }
}
