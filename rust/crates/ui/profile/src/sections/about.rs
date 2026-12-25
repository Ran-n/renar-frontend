/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:34.362952
+ Revised: 	2026/12/25 14:19:36.627990
*/

//! What the app is, who makes it, and which version runs.

use dioxus::prelude::*;
use renar_model_theme::Mode;
use renar_ui_shared::{Nav, Screen, Symbol, Theme, use_words};
use renar_ui_update::{AutomaticChecks, Updates, VersionRow, version_line};

use crate::license::license;
use crate::links::{AUTHOR, AUTHOR_EMAIL, BREREN, BREREN_SITE, about_a_problem, to_author};
use crate::numbers::ServerVersion;
use crate::person::mode_of;
use crate::tiles::{Lead, Section, Tile};

const BREREN_LIGHT: &str = include_str!("../art/breren-light.svg");
const BREREN_DARK: &str = include_str!("../art/breren-dark.svg");

/// The rows about the app. `server` is its version: `None` until it answered.
#[component]
pub fn AboutTiles(server: ReadSignal<Option<ServerVersion>>) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let server = server().map(|version| match version {
        ServerVersion::Is(version) => version,
        ServerVersion::Unavailable => words.tr("Unavailable").to_owned(),
    });
    rsx! {
        Section { label: "About",
            Tile { lead: Symbol::Info, title: words.tr("About Renar"),
                about: words.tr("The name, the mark and the palette"), onclick: move |()| nav.go(Screen::About),
            }
            Tile { lead: Symbol::Policy, title: words.tr("Legal"),
                about: words.tr("Data sources, privacy policy and terms"), onclick: move |()| nav.go(Screen::Legal),
            }
            AppVersion {}
            Tile { lead: Symbol::Dns, title: words.tr("Server version"), about: server }
            Makers {}
            Tile { lead: Symbol::Inventory, title: words.tr("Third-party licenses"),
                about: words.tr("Every package in the app, with its license"),
                onclick: move |()| nav.go(Screen::Licenses),
            }
            Tile { lead: Symbol::Bug, title: words.tr("Report a problem"), href: about_a_problem() }
        }
    }
}

/// Which version runs, its build and where it came from. On a copy that updates itself the row also checks for a
/// newer version and installs it.
#[component]
fn AppVersion() -> Element {
    let updates = use_context::<Updates>();
    let about = version_line(updates, use_words().lang());
    rsx! {
        div { class: "update-row",
            Tile { lead: Symbol::Mobile, title: "Renar", about, VersionRow {} }
            AutomaticChecks {}
        }
    }
}

/// The group, the author and the license.
#[component]
fn Makers() -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let theme = use_context::<Signal<Theme>>();
    let logo = match mode_of(&theme.read()) {
        Mode::Light => BREREN_LIGHT,
        Mode::Dark => BREREN_DARK,
    };
    let license = license().map_or_else(
        || words.tr("License").to_owned(),
        |license| format!("{} v{}", license.name, license.version),
    );
    rsx! {
        Tile { lead: Lead::Art(logo, 40), title: words.tr("Made by Breren"), about: BREREN_SITE, href: BREREN }
        Tile { lead: Symbol::Person, title: AUTHOR, about: AUTHOR_EMAIL, href: to_author() }
        Tile { lead: Symbol::Document, title: license, onclick: move |()| nav.go(Screen::License) }
    }
}
