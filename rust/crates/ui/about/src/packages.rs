/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:26.847571
+ Revised: 	2026/12/25 02:50:26.847571
*/

//! The licenses of everything the app is built with.

use std::rc::Rc;

use dioxus::prelude::*;
use renar_ui_profile::aside;
use renar_ui_shared::{Icon, Loading, Symbol, use_words};

use crate::notices::{Notices, Package};
use crate::parts::Page;

/// The list, compared by where it is: it is never changed.
#[derive(Clone)]
struct All(Rc<Notices>);

impl PartialEq for All {
    fn eq(&self, other: &Self) -> bool {
        Rc::ptr_eq(&self.0, &other.0)
    }
}

async fn load() -> Option<All> {
    match aside(Notices::read).await? {
        Ok(notices) => Some(All(Rc::new(notices))),
        Err(error) => {
            tracing::error!(%error, "the list of licenses can't be read");
            None
        }
    }
}

/// Every package; a press shows its whole notice.
#[component]
pub fn LicensesScreen() -> Element {
    let words = use_words();
    let list = use_resource(load);
    rsx! {
        Page { title: "Third-party licenses",
            match list() {
                None => rsx! { Loading {} },
                Some(None) => rsx! {
                    p { class: "about-wrong", role: "alert", {words.tr("Could not load the license text.")} }
                },
                Some(Some(all)) => rsx! { Rows { all } },
            }
        }
    }
}

#[component]
fn Rows(all: All) -> Element {
    rsx! {
        div { class: "about-packages",
            for (at , package) in all.0.packages.iter().enumerate() {
                Row { key: "{package.name} {package.version}", all: all.clone(), at }
            }
        }
    }
}

/// The package at `at`. Its text is only drawn while it is open: all of them together are too long for a page.
#[component]
fn Row(all: All, at: usize) -> Element {
    let words = use_words();
    let mut open = use_signal(|| false);
    let package = &all.0.packages[at];
    let license = if package.license.is_empty() {
        words.tr("Unknown")
    } else {
        package.license.as_str()
    };
    rsx! {
        div { class: if open() { "about-package about-open" } else { "about-package" },
            button { r#type: "button", aria_expanded: open(), onclick: move |_| open.toggle(),
                span {
                    {package.name.clone()}
                    small { {about(package, license)} }
                }
                Icon { symbol: Symbol::Chevron, size: 20 }
            }
            if open() {
                p { class: "about-text", lang: "en", {all.0.text(package)} }
            }
        }
    }
}

fn about(package: &Package, license: &str) -> String {
    if package.version.is_empty() {
        license.to_owned()
    } else {
        format!("{} · {license}", package.version)
    }
}
