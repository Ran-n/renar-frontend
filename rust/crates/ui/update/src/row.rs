/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:28.970907
+ Revised: 	2026/12/25 14:19:28.970907
*/

//! The profile's version row: which version runs, its build and where it came from, and, on a copy that updates
//! itself, the check and the update.

use dioxus::prelude::*;
use renar_model_i18n::Lang;
use renar_platform_update::target::{VERSION, build_id, channel};
use renar_platform_update::{Snapshot, State};
use renar_ui_shared::{MARK, Screen, use_return, use_words};

use crate::state::{Runs, Updates};
use crate::wording::{Desk, Stamp, clock, phone_line, source_text, status_text, version_label};

/// The version row's second line, redrawn as the update moves.
#[must_use]
pub fn version_line(updates: Updates, lang: Lang) -> String {
    let stamp = Stamp {
        version: VERSION,
        number: (updates.build)(),
        commit: build_id(),
        channel: channel(),
    };
    let label = version_label(stamp, lang);
    let snapshot = updates.snapshot.read();
    match (updates.copy)() {
        Runs::Phone => phone_line(&label, &snapshot, lang),
        Runs::Computer => {
            let (skipped, answered) = (updates.skipped.read(), snapshot.answered.map(clock));
            let desk = Desk {
                skipped: skipped.as_deref(),
                answered: answered.as_deref(),
            };
            format!("{label}\n{}", status_text(&snapshot, desk, lang))
        }
        Runs::Other if cfg!(not(target_os = "android")) => {
            format!("{label}\n{}", source_text(lang))
        }
        Runs::Other => label,
    }
}

/// What ends the version row on a copy that updates itself: "Check now" and, with an update on offer, the way to
/// it. Nothing on any other copy. It asks the feed again each time the profile comes back into view.
#[component]
pub fn VersionRow() -> Element {
    let updates = use_context::<Updates>();
    let lang = use_words().lang();
    use_hook(|| updates.look());
    use_return(Screen::Profile, move || updates.look());
    let copy = (updates.copy)();
    if copy == Runs::Other {
        return rsx! {};
    }
    let snapshot = updates.snapshot.read();
    let skipped = updates.skipped.read();
    let version = snapshot.offer.as_ref().map(|offer| offer.version.as_str());
    let is_skipped = version.is_some() && version == skipped.as_deref();
    rsx! {
        span { class: "update-row-actions",
            if snapshot.state == State::Downloading {
                span { class: "update-working working", role: "progressbar", dangerous_inner_html: MARK }
                if copy == Runs::Computer {
                    button { class: "text", r#type: "button", onclick: move |_| updates.cancel(), {lang.tr("Cancel")} }
                }
            } else {
                button { class: "text", r#type: "button", disabled: (updates.checking)(),
                    onclick: move |_| updates.check_now(), {lang.tr("Check now")}
                }
            }
            if copy == Runs::Computer && snapshot.state == State::Available {
                if is_skipped {
                    button { class: "text", r#type: "button", onclick: move |_| updates.stop_skipping(),
                        {lang.tr("Stop skipping")}
                    }
                } else {
                    button { class: "text", r#type: "button", onclick: move |_| updates.skip(),
                        {lang.tr("Skip this version")}
                    }
                }
            }
            if let Some(label) = go_label(copy, &snapshot, lang) {
                button { class: "update-go", r#type: "button", onclick: move |_| updates.update(), {label} }
            }
        }
    }
}

/// What the row's button says, or `None` when there is nothing to start.
fn go_label(copy: Runs, snapshot: &Snapshot, lang: Lang) -> Option<&'static str> {
    match (copy, snapshot.state) {
        (Runs::Computer, State::Ready) => Some(lang.tr("Update and restart")),
        (_, State::Available | State::Ready) if snapshot.offer.is_some() => Some(lang.tr("Update")),
        _ => None,
    }
}

/// Whether a computer's copy checks by itself, and the way to change it: `None` on any other copy.
#[must_use]
pub fn automatic_checks(updates: &Updates) -> Option<bool> {
    ((updates.copy)() == Runs::Computer).then(|| (updates.automatic)())
}

/// The switch "Check for updates automatically", on a computer's copy only: nothing on the others, so the caller
/// needs no rule of its own.
#[component]
pub fn AutomaticChecks() -> Element {
    let updates = use_context::<Updates>();
    let lang = use_words().lang();
    let Some(on) = automatic_checks(&updates) else {
        return rsx! {};
    };
    rsx! {
        button { class: "update-switch", r#type: "button", role: "switch", aria_checked: on,
            onclick: move |_| updates.flip_automatic(),
            span { {lang.tr("Check for updates automatically")} }
            span { class: if on { "update-toggle update-on" } else { "update-toggle" }, i {} }
        }
    }
}
