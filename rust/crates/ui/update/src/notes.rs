/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:28.927193
+ Revised: 	2026/12/25 14:19:28.927193
*/

//! What a release says about itself, in a dialog the banner opens.

use dioxus::prelude::*;
use renar_platform_update::State;
use renar_ui_shared::{Dialog, use_words};

use crate::state::Updates;
use crate::wording::available_text;

/// The offered release's notes, with the way to update from there.
#[component]
pub fn Notes() -> Element {
    let updates = use_context::<Updates>();
    let lang = use_words().lang();
    let mut open = updates.notes;
    let snapshot = updates.snapshot.read();
    let Some(offer) = &snapshot.offer else {
        return rsx! {};
    };
    let notes = offer.notes.clone().unwrap_or_default();
    let waiting = matches!(snapshot.state, State::Available | State::Ready);
    rsx! {
        Dialog { title: available_text(&offer.version, lang), onclose: move |()| open.set(false),
            actions: rsx! {
                button { class: "text", r#type: "button", onclick: move |_| open.set(false), {lang.tr("Later")} }
                if waiting {
                    button { class: "text", r#type: "button", onclick: move |_| updates.update(), {lang.tr("Update")} }
                }
            },
            div { class: "update-notes",
                for (number, paragraph) in paragraphs(&notes).into_iter().enumerate() {
                    p { key: "{number}", {paragraph} }
                }
            }
        }
    }
}

/// The notes as paragraphs: the server keeps them as plain text, a blank line between two.
#[must_use]
pub fn paragraphs(notes: &str) -> Vec<String> {
    let text = notes.replace("\r\n", "\n");
    let parts = text
        .split("\n\n")
        .map(str::trim)
        .filter(|part| !part.is_empty());
    parts.map(str::to_owned).collect()
}

#[cfg(test)]
mod tests {
    use super::paragraphs;

    #[test]
    fn notes_are_split_at_their_blank_lines() {
        let notes = "Faster screens.\r\n\r\n- One\n- Two\n\n\n  \n\nThanks.";
        assert_eq!(
            paragraphs(notes),
            ["Faster screens.", "- One\n- Two", "Thanks."]
        );
        assert!(paragraphs("  \n").is_empty());
    }
}
