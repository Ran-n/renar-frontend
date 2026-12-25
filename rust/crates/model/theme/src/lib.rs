/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:19:06.411487
+ Revised: 	2026/12/25 02:50:49.416509
*/

//! Renar's themes: the built-in ones, the ones people build, and every colour each paints.
//!
//! A theme is a seed colour that Material's rules turn into a whole scheme (`material-colors`, the 2021 rules, as
//! Flutter), with the colours it names itself laid over it. The built-in ones are written by `scripts/themes.py` from
//! the Flet app's, and `tests/flutter.json` holds what that app paints.

mod built_in;
mod custom;
mod hex;
mod look;

pub use built_in::BUILT_IN;
pub use custom::{ACCENTS, Custom, Mode, ROLES};
pub use hex::{Hex, NotHex};
pub use look::{Look, readable_in_app};

/// A theme that comes with the app.
#[derive(Debug, PartialEq, Eq)]
pub struct BuiltIn {
    /// What it is saved and sent to the server as.
    pub name: &'static str,
    /// Its name on screen, a text to translate.
    pub label: &'static str,
    /// Whether it is dark on light.
    pub light: bool,
    /// Whether picking it needs premium.
    pub premium: bool,
    page: &'static str,
    seed: &'static str,
    roles: &'static [(&'static str, &'static str)],
    accents: &'static [(&'static str, &'static str)],
    text: &'static [(&'static str, &'static str)],
}

impl BuiltIn {
    /// The theme everyone starts with.
    #[must_use]
    pub fn default_one() -> &'static Self {
        &BUILT_IN[0]
    }

    /// The theme saved as `name`, or `None` for one this version doesn't have.
    #[must_use]
    pub fn named(name: &str) -> Option<&'static Self> {
        BUILT_IN.iter().find(|theme| theme.name == name)
    }
}
