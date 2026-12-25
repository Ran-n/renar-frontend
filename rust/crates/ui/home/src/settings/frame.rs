/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:29.936383
+ Revised: 	2026/12/25 02:50:29.936383
*/

//! What both settings share: the bar with the way back, and what shows until the account is there.

use dioxus::prelude::*;
use renar_platform_api::ApiError;
use renar_ui_shared::{Icon, IconButton, Loading, Nav, Symbol, use_words};

/// How far the screen's load is.
#[derive(Debug, Clone, PartialEq)]
pub enum Stage {
    /// Nothing to show yet.
    Loading,
    /// It failed.
    Failed(ApiError),
    /// The screen can be drawn.
    Ready,
}

/// A setting's page called `title`, already translated. `children` show once it is ready.
#[component]
pub fn Frame(title: String, stage: Stage, onretry: EventHandler, children: Element) -> Element {
    let nav = use_context::<Nav>();
    let words = use_words();
    rsx! {
        div { class: "screen",
            header { class: "bar",
                IconButton { symbol: Symbol::Back, label: "Back", onclick: move |_| nav.back() }
                h1 { {title} }
            }
            match stage {
                Stage::Loading => rsx! { Loading {} },
                Stage::Failed(error) => rsx! {
                    main { class: "home-settings",
                        p { class: "home-problem", role: "alert", {words.error(&error)} }
                        button { class: "home-outlined home-with-icon", r#type: "button", onclick: move |_| onretry.call(()),
                            Icon { symbol: Symbol::Refresh, size: 18 }
                            {words.tr("Try again")}
                        }
                    }
                },
                Stage::Ready => rsx! { main { class: "home-settings", {children} } },
            }
        }
    }
}

/// The crown that says something needs premium.
#[component]
pub fn Crown(size: u32) -> Element {
    rsx! { span { class: "home-crown", width: "{size}px", height: "{size}px", dangerous_inner_html: CROWN } }
}

const CROWN: &str = include_str!("crown.svg");
