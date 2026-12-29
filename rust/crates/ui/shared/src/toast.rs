/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:11.676253
+ Revised: 	2026/12/29 20:30:03.037691
*/

//! Short news at the foot of the screen, gone after a few seconds.

use std::time::Duration;

use dioxus::prelude::*;

const STAYS: Duration = Duration::from_secs(4);
/// For a count that the next press replaces.
const BRIEFLY: Duration = Duration::from_millis(700);

#[derive(Debug, Clone, PartialEq, Eq)]
struct Toast {
    number: u32,
    text: String,
    /// `alert` for a failure, `status` for the rest.
    role: &'static str,
    stays: Duration,
}

/// The news on screen, shared through the context.
#[derive(Clone, Copy, PartialEq)]
pub struct Toasts(Signal<Option<Toast>>);

impl Toasts {
    /// Nothing to say. Call it inside a component.
    #[must_use]
    pub fn new() -> Self {
        Self(Signal::new(None))
    }

    /// Says that something was done.
    pub fn say(self, text: impl Into<String>) {
        self.show(text.into(), "status", STAYS);
    }

    /// Says something the next press makes old.
    pub fn flash(self, text: impl Into<String>) {
        self.show(text.into(), "status", BRIEFLY);
    }

    /// Says that something failed.
    pub fn complain(self, text: impl Into<String>) {
        self.show(text.into(), "alert", STAYS);
    }

    /// What is on screen.
    #[cfg(any(test, feature = "testing"))]
    #[must_use]
    pub fn now(self) -> Option<String> {
        self.0.peek().as_ref().map(|toast| toast.text.clone())
    }

    fn show(mut self, text: String, role: &'static str, stays: Duration) {
        let number = self.0.peek().as_ref().map_or(0, |last| last.number + 1);
        self.0.set(Some(Toast {
            number,
            text,
            role,
            stays,
        }));
    }

    fn end(mut self, number: u32) {
        if self
            .0
            .peek()
            .as_ref()
            .is_some_and(|now| now.number == number)
        {
            self.0.set(None);
        }
    }
}

impl Default for Toasts {
    fn default() -> Self {
        Self::new()
    }
}

/// Where the news shows, above every screen.
#[component]
pub fn ToastLayer() -> Element {
    let toasts = use_context::<Toasts>();
    let now = toasts.0.read().clone();
    rsx! {
        if let Some(toast) = now {
            OneToast { key: "{toast.number}", toast }
        }
    }
}

#[component]
fn OneToast(toast: Toast) -> Element {
    let toasts = use_context::<Toasts>();
    let (number, stays) = (toast.number, toast.stays);
    use_future(move || async move {
        renar_platform_time::sleep(stays).await;
        toasts.end(number);
    });
    rsx! {
        div { class: if toast.role == "alert" { "notice failed" } else { "notice" }, role: toast.role, {toast.text} }
    }
}
