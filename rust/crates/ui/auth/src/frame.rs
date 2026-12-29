/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:08.528088
+ Revised: 	2026/12/29 20:30:01.634524
*/

//! What the screens before the first one share: the frame, the language's button and the way to another server.

use std::time::Duration;
use renar_platform_time::Instant;

use dioxus::core::{provide_root_context, try_consume_context};
use dioxus::prelude::*;
use renar_model_i18n::fill;
use renar_platform_api::Api;
use renar_platform_settings::Settings;
use renar_ui_shared::{
    Field, Flag, Holds, MARK, PickLanguage, Toasts, Words, pick_language, use_words,
};

/// Where the address of another server is kept.
pub const SERVER: &str = "renar.server";
/// Presses on the name that show the server's field, and that hide it again.
const TO_SHOW: u32 = 10;
const TO_HIDE: u32 = 5;
/// The countdown starts this close to the last press.
const HINTS: u32 = 5;
/// Presses further apart than this start over.
const TOGETHER: Duration = Duration::from_millis(1500);

/// Presses on the name so far.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
struct Presses {
    count: u32,
    last: Option<Instant>,
}

impl Presses {
    /// Counts one at `now`; answers how many of `target` are left, 0 starting over.
    fn press(&mut self, now: Instant, target: u32) -> u32 {
        let together = self
            .last
            .is_some_and(|last| now.duration_since(last) <= TOGETHER);
        self.count = if together { self.count + 1 } else { 1 };
        self.last = Some(now);
        let left = target.saturating_sub(self.count);
        if left == 0 {
            self.count = 0;
        }
        left
    }
}

/// The address requests go to. Signing in stays built under signing up, and either can change it: what one knows of the
/// server is then of the one before.
#[derive(Clone, Copy)]
struct InUse(Signal<String>);

fn in_use() -> Signal<String> {
    let InUse(address) = try_consume_context().unwrap_or_else(|| {
        let address = consume_context::<Api>().address();
        provide_root_context(InUse(Signal::new_in_scope(address, ScopeId::ROOT)))
    });
    address
}

/// The field for another server's address, hidden until the name is pressed ten times.
#[derive(Clone, Copy, PartialEq)]
pub struct Server {
    pub shown: Signal<bool>,
    pub typed: Signal<String>,
    /// Counts the times the other screen changed the address, so the field shows the new one.
    round: Signal<u32>,
    in_use: Signal<String>,
    problem: Signal<&'static str>,
    presses: Signal<Presses>,
}

/// What came of the address typed.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Applied {
    /// It is the one in use already.
    Same,
    /// Requests go to another server from now on.
    Changed,
    /// This build may not use it; the reason is on the field.
    Refused,
}

pub fn use_server() -> Server {
    let in_use = use_hook(in_use);
    let mut typed = use_signal(|| in_use.peek().clone());
    let mut round = use_signal(|| 0);
    use_effect(move || {
        let address = in_use();
        if *typed.peek() != address {
            typed.set(address);
            round += 1;
        }
    });
    Server {
        shown: use_signal(|| false),
        typed,
        round,
        in_use,
        problem: use_signal(|| ""),
        presses: use_signal(Presses::default),
    }
}

impl Server {
    fn pressed(mut self, words: Words) {
        let shown = *self.shown.peek();
        let target = if shown { TO_HIDE } else { TO_SHOW };
        let left = self.presses.write().press(Instant::now(), target);
        if left == 0 {
            self.shown.set(!shown);
        } else if left <= HINTS {
            let line = hint((shown, left), words);
            consume_context::<Toasts>().flash(fill(line, &[("n", &left.to_string())]));
        }
    }

    /// The address requests go to; the caller is redrawn, or runs again, when it changes.
    pub fn address(self) -> String {
        (self.in_use)()
    }

    /// Whether the field has another address than the one in use; the caller is redrawn when that changes.
    pub fn is_edited(self) -> bool {
        let typed = self.typed.read();
        !typed.trim().is_empty() && typed.trim() != *self.in_use.read()
    }

    /// Points the client at the address typed.
    pub fn apply(mut self) -> Applied {
        let address = self.typed.peek().trim().to_owned();
        let api = consume_context::<Api>();
        let before = api.address();
        if address.is_empty() || address == before {
            self.problem.set("");
            return Applied::Same;
        }
        if !api.use_server(&address) {
            tracing::warn!("refused an address without https");
            self.problem.set("Use an https:// address");
            return Applied::Refused;
        }
        self.problem.set("");
        let now = api.address();
        consume_context::<Settings>().set(SERVER, &now);
        if now == before {
            return Applied::Same; // written in another way
        }
        self.in_use.set(now);
        Applied::Changed
    }
}

/// What `left` more taps on the mark do to a field that is `shown` or not.
fn hint((shown, left): (bool, u32), words: Words) -> &'static str {
    match (shown, left) {
        (true, 1) => words.tr("{n} more tap to hide server settings"),
        (true, _) => words.tr("{n} more taps to hide server settings"),
        (false, 1) => words.tr("{n} more tap to reveal server settings"),
        (false, _) => words.tr("{n} more taps to reveal server settings"),
    }
}

/// The field, once it is shown.
#[component]
pub fn ServerField(server: Server) -> Element {
    let words = use_words();
    rsx! {
        if (server.shown)() {
            // only a list's items are built anew when their key changes, which is what shows another address
            for round in [(server.round)()] {
                Field { key: "{round}", label: "Server", value: server.typed, holds: Holds::Address }
            }
            p { class: "under-field", {words.tr("e.g. https://api.example.org")} }
            if !server.problem.read().is_empty() {
                p { class: "under-field wrong", role: "alert", {words.tr(*server.problem.read())} }
            }
        }
    }
}

/// The frame of signing in and signing up: Renar's mark and name, the language's button, and `children`.
#[component]
pub fn Frame(server: Server, children: Element) -> Element {
    let words = use_words();
    rsx! {
        main { class: "screen signed-out",
            Language {}
            div { class: "form",
                div { dangerous_inner_html: MARK }
                h1 { onclick: move |_| server.pressed(words), "Renar" }
                {children}
            }
        }
    }
}

/// Changes the language before there is an account to keep it: the first sign-in tells the account.
#[component]
fn Language() -> Element {
    let words = use_words();
    let mut open = use_signal(|| false);
    let lang = words.lang();
    rsx! {
        button {
            class: "icon-button language", r#type: "button", aria_haspopup: "dialog",
            aria_label: "{words.tr(\"Language\")}: {lang.native_name()}", onclick: move |_| open.set(true),
            Flag { lang }
        }
        if open() {
            PickLanguage {
                onclose: move |()| open.set(false),
                onpick: move |lang: renar_model_i18n::Lang| {
                    open.set(false);
                    pick_language(lang);
                },
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use std::time::Duration;
    use renar_platform_time::Instant;

    use super::Presses;

    #[test]
    fn ten_quick_presses_are_needed_and_a_pause_starts_over() {
        let (mut presses, start) = (Presses::default(), Instant::now());
        let at = |millis| start + Duration::from_millis(millis);
        let left: Vec<_> = (0..10).map(|n| presses.press(at(n * 300), 10)).collect();
        assert_eq!(left, [9, 8, 7, 6, 5, 4, 3, 2, 1, 0]);
        assert_eq!(presses.press(at(3000), 5), 4, "the next count is a new one");
        assert_eq!(presses.press(at(6000), 5), 4, "too late to go on");
    }
}
