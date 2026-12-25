/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:10.913973
+ Revised: 	2026/12/25 02:17:10.913973
*/

//! Notices that stay in the page: an icon, a line, and a bar in the colour of how much it matters.

use dioxus::prelude::*;

use crate::{Icon, Symbol};

/// How much a notice matters.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Tone {
    /// Good to know.
    Info,
    /// Something to do soon.
    Reminder,
    /// Something is going wrong.
    Warning,
    /// Something will be lost.
    Danger,
}

impl Tone {
    const fn class(self) -> &'static str {
        match self {
            Self::Info => "card info",
            Self::Reminder => "card reminder",
            Self::Warning => "card warning",
            Self::Danger => "card danger",
        }
    }
}

/// A notice around `children`.
#[component]
pub fn Card(symbol: Symbol, tone: Tone, children: Element) -> Element {
    rsx! {
        div { class: tone.class(),
            span { class: "mark-of", Icon { symbol, size: 16 } }
            {children}
        }
    }
}
