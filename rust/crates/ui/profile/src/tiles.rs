/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:34.743058
+ Revised: 	2026/12/25 02:50:34.743058
*/

//! The rows the profile is made of, in titled groups.

use dioxus::prelude::*;
use renar_ui_shared::{Icon, Symbol, use_words};

/// What a row starts with.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Lead {
    /// One of the icons.
    Symbol(Symbol),
    /// A drawing of its own: its SVG, and its side in pixels.
    Art(&'static str, u32),
}

impl From<Symbol> for Lead {
    fn from(symbol: Symbol) -> Self {
        Self::Symbol(symbol)
    }
}

/// A group of rows under `label`, a text to translate.
#[component]
pub fn Section(label: &'static str, children: Element) -> Element {
    let words = use_words();
    rsx! {
        section { class: "profile-section",
            h2 { {words.tr(label)} }
            {children}
        }
    }
}

/// A row: what leads it, `title` over `about`, and `children` at its end. With `href` it opens that address outside the
/// app; with `onclick` it is a button, with the arrow of a screen to open unless `chevron` is off.
#[component]
pub fn Tile(
    #[props(into)] lead: Lead,
    title: String,
    about: Option<String>,
    href: Option<String>,
    onclick: Option<EventHandler>,
    #[props(default = true)] chevron: bool,
    children: Element,
) -> Element {
    let leads_on = chevron && (href.is_some() || onclick.is_some());
    let inside = rsx! {
        Leading { lead }
        Lines { title, about }
        {children}
        if leads_on {
            span { class: "profile-end", Icon { symbol: Symbol::Chevron } }
        }
    };
    match (href, onclick) {
        (Some(href), _) => rsx! { a { class: "profile-tile", href, {inside} } },
        (None, Some(onclick)) => rsx! {
            button { class: "profile-tile", r#type: "button", onclick: move |_| onclick.call(()), {inside} }
        },
        (None, None) => rsx! { div { class: "profile-tile", {inside} } },
    }
}

#[component]
fn Leading(lead: Lead) -> Element {
    rsx! {
        span { class: "profile-lead",
            match lead {
                Lead::Symbol(symbol) => rsx! { Icon { symbol } },
                Lead::Art(art, side) => rsx! {
                    span { class: "profile-art", style: "width: {side}px; height: {side}px;", dangerous_inner_html: art }
                },
            }
        }
    }
}

#[component]
fn Lines(title: String, about: Option<String>) -> Element {
    rsx! {
        span { class: "profile-lines",
            span { {title} }
            if let Some(about) = about {
                small { {about} }
            }
        }
    }
}

/// A row that is on or off.
#[component]
pub fn SwitchRow(
    #[props(into)] lead: Lead,
    title: String,
    about: String,
    on: bool,
    onflip: EventHandler<bool>,
) -> Element {
    rsx! {
        button { class: "profile-tile", r#type: "button", role: "switch", aria_checked: on,
            onclick: move |_| onflip.call(!on),
            Leading { lead }
            Lines { title, about }
            span { class: if on { "profile-switch profile-on" } else { "profile-switch" }, i {} }
        }
    }
}
