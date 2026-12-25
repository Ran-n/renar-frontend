/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:43.210297
+ Revised: 	2026/12/25 02:50:43.210297
*/

//! The parts the screens about numbers and people are put together from.

use dioxus::prelude::*;
use renar_ui_shared::{Account, Icon, IconButton, Loading, Nav, Symbol, use_words};

use crate::Numbers;

/// The key `name` is kept under for the signed-in reader, as the Flet app kept it.
#[must_use]
pub fn own_key(name: &str) -> String {
    let user = consume_context::<Account>().now();
    user.map_or_else(|| name.to_owned(), |user| format!("{name}.{}", user.id))
}

/// A screen opened from another: the way back, its name, `actions` beside it, and `children` under it. They scroll by
/// themselves.
#[component]
pub fn Page(title: String, actions: Option<Element>, children: Element) -> Element {
    let nav = use_context::<Nav>();
    rsx! {
        div { class: "screen",
            header { class: "bar",
                IconButton { symbol: Symbol::Back, label: "Back", onclick: move |_| nav.back() }
                h1 { {title} }
                {actions}
            }
            {children}
        }
    }
}

/// Why something didn't load, and the way to try again.
#[component]
pub fn Failure(text: String, onretry: EventHandler) -> Element {
    let words = use_words();
    rsx! {
        div { class: "stats-failure",
            p { role: "alert", {text} }
            button { class: "stats-outlined", r#type: "button", onclick: move |_| onretry.call(()),
                Icon { symbol: Symbol::Refresh, size: 18 }
                span { {words.tr("Try again")} }
            }
        }
    }
}

/// What a screen of statistics shows while there are none: that they are coming, or that they didn't. `onretry` asks again; it comes
/// from the screen, which stays when this goes. `onretry` asks again; it comes
/// from the screen, which stays when this goes. `onretry` asks
/// again; it comes from the screen, which stays when this goes.
#[component]
pub fn Waiting(numbers: Numbers, onretry: EventHandler) -> Element {
    let words = use_words();
    rsx! {
        if (numbers.failed)() {
            Failure { text: words.tr("Could not load stats"), onretry }
        } else {
            Loading {}
        }
    }
}

/// The colour of an icon, one of the theme's accents.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Accent {
    Aqua,
    Blue,
    Green,
    Orange,
    Purple,
    Red,
    Yellow,
}

impl Accent {
    const fn class(self) -> &'static str {
        match self {
            Self::Aqua => "stats-aqua",
            Self::Blue => "stats-blue",
            Self::Green => "stats-green",
            Self::Orange => "stats-orange",
            Self::Purple => "stats-purple",
            Self::Red => "stats-red",
            Self::Yellow => "stats-yellow",
        }
    }
}

/// One number in a box: its icon, itself, and what it counts.
#[component]
pub fn Figure(symbol: Symbol, accent: Accent, value: String, label: &'static str) -> Element {
    let words = use_words();
    rsx! {
        div { class: "stats-figure",
            span { class: accent.class(), Icon { symbol, size: 28 } }
            b { {value} }
            small { {words.tr(label)} }
        }
    }
}

/// A row that leads to another screen.
#[component]
pub fn LinkRow(
    symbol: Symbol,
    accent: Accent,
    title: String,
    subtitle: String,
    onclick: EventHandler,
) -> Element {
    rsx! {
        Lead { title, subtitle, onclick, icon: rsx! {
            span { class: accent.class(), Icon { symbol } }
        } }
    }
}

/// The same for something only premium accounts have.
#[component]
pub fn LockedRow(title: String, subtitle: String, onclick: EventHandler) -> Element {
    rsx! {
        Lead { title, subtitle, onclick, icon: rsx! {
            span { class: "stats-locked",
                Icon { symbol: Symbol::Crown }
                span { Icon { symbol: Symbol::Lock, size: 9 } }
            }
        } }
    }
}

#[component]
fn Lead(icon: Element, title: String, subtitle: String, onclick: EventHandler) -> Element {
    rsx! {
        button { class: "stats-link", r#type: "button", onclick: move |_| onclick.call(()),
            {icon}
            span { class: "stats-grow",
                b { {title} }
                small { {subtitle} }
            }
            Icon { symbol: Symbol::Chevron }
        }
    }
}

/// One bar of a chart.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Bar {
    /// What it counts.
    pub name: String,
    /// How many.
    pub count: i32,
}

/// How long the bar of `count` is, in hundredths of the longest one's.
fn share(count: i32, most: i32) -> f64 {
    if count <= 0 || most <= 0 {
        return 0.0;
    }
    f64::from(count) / f64::from(most) * 100.0
}

/// A chart of `bars`, one under the other, the longest as wide as there is room.
#[component]
pub fn Bars(bars: Vec<Bar>) -> Element {
    let most = bars.iter().map(|bar| bar.count).max().unwrap_or_default();
    rsx! {
        dl { class: "stats-bars",
            for Bar { name , count } in bars {
                div { key: "{name}",
                    dt { {name.clone()} }
                    dd {
                        i { class: if count <= 0 { "stats-none" }, width: "{share(count, most)}%" }
                        if count > 0 {
                            span { "{count}" }
                        }
                    }
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::share;

    #[test]
    fn bars_are_measured_against_the_longest() {
        let near = |a: f64, b: f64| (a - b).abs() < 1e-9;
        assert!(near(share(5, 10), 50.0));
        assert!(near(share(10, 10), 100.0));
        assert!(near(share(0, 10), 0.0));
        assert!(near(share(0, 0), 0.0));
    }
}
