/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.698737
+ Revised: 	2026/12/25 02:50:45.698737
*/

//! The frame of a settings' screen: its name, the way back, and what is on it.

use dioxus::prelude::*;
use renar_ui_shared::{IconButton, Nav, Symbol};

/// A screen named `title` around `children`, with `actions` at the end of its bar.
#[component]
pub fn Page(
    title: String,
    #[props(default = VNode::empty())] actions: Element,
    children: Element,
) -> Element {
    let nav = use_context::<Nav>();
    rsx! {
        div { class: "screen",
            header { class: "bar",
                IconButton { symbol: Symbol::Back, label: "Back", onclick: move |_| nav.back() }
                h1 { {title} }
                {actions}
            }
            main { class: "page themes", {children} }
        }
    }
}
