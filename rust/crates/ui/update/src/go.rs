/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 20:18:01.512606
+ Revised: 	2026/12/27 20:18:01.512606
*/

//! The button that starts an update.

use dioxus::prelude::*;
use renar_platform_update::install::can_install;

use crate::state::{Runs, Updates};
use crate::wording::RELEASES_PAGE;

/// Goes on with the update, as `label` says. A portable copy has no installer to do it, so there it is a link to the
/// releases' page.
#[component]
pub fn Go(#[props(default = "update-go")] class: &'static str, label: &'static str) -> Element {
    let updates = use_context::<Updates>();
    let installs = use_hook(can_install);
    if (updates.copy)() == Runs::Computer && !installs {
        return rsx! { a { class, href: RELEASES_PAGE, {label} } };
    }
    rsx! {
        button { class, r#type: "button", onclick: move |_| updates.update(), {label} }
    }
}
