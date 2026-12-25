/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.866413
+ Revised: 	2026/12/25 02:50:44.866413
*/

//! The small things every post has: its buttons and its day.

use dioxus::prelude::*;
use jiff::Timestamp;
use jiff::tz::TimeZone;
use renar_ui_shared::{Icon, Symbol, Words, use_words};
use renar_ui_watch::day_text;

/// The day `moment` was on this device's clock.
pub fn written_on(moment: Timestamp, words: Words) -> String {
    day_text(moment.to_zoned_datetime(TimeZone::system()).date(), words)
}

/// A button of a row of them, smaller than the ones that stand alone. `label` is a text to translate; `bad` draws it in
/// the colour of errors. Without `onclick` it is unavailable.
#[component]
pub fn SmallButton(
    symbol: Symbol,
    label: &'static str,
    #[props(default)] bad: bool,
    onclick: Option<EventHandler>,
) -> Element {
    let words = use_words();
    let label = words.tr(label);
    rsx! {
        button {
            class: if bad { "talk-small bad" } else { "talk-small" },
            r#type: "button", title: label, aria_label: label, disabled: onclick.is_none(),
            onclick: move |_| {
                if let Some(onclick) = onclick {
                    onclick.call(());
                }
            },
            Icon { symbol, size: 18 }
        }
    }
}
