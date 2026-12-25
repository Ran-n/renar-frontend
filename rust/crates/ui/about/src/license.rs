/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:26.659030
+ Revised: 	2026/12/25 02:50:26.659030
*/

//! Renar's own license.

use dioxus::prelude::*;
use renar_ui_profile::LICENSE;

use crate::parts::Page;

/// The whole text, to read and to select.
#[component]
pub fn LicenseScreen() -> Element {
    rsx! {
        Page { title: "License",
            p { class: "about-text", lang: "en", {LICENSE} }
        }
    }
}
