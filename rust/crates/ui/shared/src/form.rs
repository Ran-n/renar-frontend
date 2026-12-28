/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:11.292500
+ Revised: 	2026/12/28 07:30:14.807242
*/

//! What every form is made of: fields, the line that says what is wrong, and the button that sends it.

use dioxus::prelude::*;

use crate::{Icon, IconButton, MARK, Symbol, use_words};

/// What a field holds, which decides the keyboard and what a password manager fills in.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum Holds {
    /// Any text.
    #[default]
    Text,
    /// A username, or an address used as one.
    Username,
    /// An email address.
    Email,
    /// The account's password.
    Password,
    /// A password being chosen.
    NewPassword,
    /// An authenticator's code or a recovery code.
    Code,
    /// The six digits sent by email.
    Digits,
    /// A web address.
    Address,
}

impl Holds {
    const fn autocomplete(self) -> &'static str {
        match self {
            Self::Text | Self::Address => "off",
            Self::Username => "username",
            Self::Email => "email",
            Self::Password => "current-password",
            Self::NewPassword => "new-password",
            Self::Code | Self::Digits => "one-time-code",
        }
    }

    const fn keyboard(self) -> &'static str {
        match self {
            Self::Email => "email",
            Self::Digits => "numeric",
            Self::Address => "url",
            _ => "text",
        }
    }

    const fn is_secret(self) -> bool {
        matches!(self, Self::Password | Self::NewPassword)
    }
}

/// A field with its label on the frame; what is typed goes to `value`. It keeps its own text: writing it back from here
/// loses letters when typing is fast, so to empty one give it another `key`.
#[component]
pub fn Field(
    label: &'static str,
    value: Signal<String>,
    #[props(default)] holds: Holds,
    #[props(default)] disabled: bool,
    /// Whether the cursor starts here.
    #[props(default)]
    first: bool,
    /// Runs after each change.
    onedit: Option<EventHandler<String>>,
) -> Element {
    let words = use_words();
    let mut value = value;
    let mut shown = use_signal(|| false);
    let start = use_hook(|| value.peek().clone());
    let secret = holds.is_secret();
    rsx! {
        label { class: if holds == Holds::Digits { "field digits" } else { "field" },
            span { {words.tr(label)} }
            input {
                r#type: if secret && !shown() { "password" } else { "text" },
                dir: matches!(holds, Holds::Text | Holds::Username).then_some("auto"),
                autocomplete: holds.autocomplete(), inputmode: holds.keyboard(), autocapitalize: "none",
                spellcheck: "false", disabled,
                initial_value: start,
                oninput: move |event| {
                    let typed = event.value();
                    let kept = if holds == Holds::Digits { six_digits(&typed) } else { typed.clone() };
                    if kept != typed {
                        document::eval(&format!("document.activeElement.value = '{kept}'"));
                    }
                    value.set(kept.clone());
                    if let Some(onedit) = onedit {
                        onedit.call(kept);
                    }
                },
                onmounted: move |field| async move {
                    if first {
                        // a field that can't take the cursor still works
                        drop(field.set_focus(true).await);
                    }
                },
            }
            if secret {
                IconButton {
                    symbol: if shown() { Symbol::EyeOff } else { Symbol::Eye },
                    label: "Show password", onclick: move |_| shown.toggle(),
                }
            }
        }
    }
}

/// The first six digits of `typed`: a pasted "123 456" has a space.
fn six_digits(typed: &str) -> String {
    typed.chars().filter(char::is_ascii_digit).take(6).collect()
}

/// What is wrong, read out when it appears; nothing while `text` is empty.
#[component]
pub fn Problem(text: String) -> Element {
    rsx! { p { class: "problem", role: "alert", {text} } }
}

/// The form's one main button: an icon named by `label`, or Renar's mark while `busy`.
#[component]
pub fn Submit(
    symbol: Symbol,
    label: String,
    busy: bool,
    /// Whether it can be pressed.
    #[props(default = true)]
    ready: bool,
) -> Element {
    rsx! {
        button { class: "primary", r#type: "submit", aria_label: label, aria_busy: busy, disabled: busy || !ready,
            if busy {
                span { class: "working", dangerous_inner_html: MARK }
            } else {
                Icon { symbol }
            }
        }
    }
}

/// A place that is being filled in: Renar's mark.
#[component]
pub fn Loading() -> Element {
    rsx! { div { class: "loading", dangerous_inner_html: MARK } }
}

#[cfg(test)]
mod tests {
    use super::six_digits;

    #[test]
    fn a_code_keeps_only_its_digits_however_it_was_pasted() {
        assert_eq!(six_digits("123 456"), "123456");
        assert_eq!(six_digits("code: 12-34-56-78"), "123456");
        assert_eq!(six_digits("abc"), "");
    }
}
