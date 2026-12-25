/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:19:06.482229
+ Revised: 	2026/12/24 23:19:06.482229
*/

//! A theme somebody built, as the Flet app saves it.

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

/// Dark on light, or light on dark.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Mode {
    /// Dark on light.
    Light,
    /// Light on dark.
    Dark,
}

/// A theme somebody built. Its colours are kept as they were saved: one that isn't a colour is passed over when it is
/// painted, so a damaged theme never stops the app.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Custom {
    /// Its number on this device; none before it is saved.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub id: Option<u64>,
    /// Its name.
    pub name: String,
    /// Dark on light, or light on dark.
    pub mode: Mode,
    /// The colour the whole scheme comes from.
    pub seed_color: String,
    /// The scheme's own colours it names: primary, secondary, tertiary, error.
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    pub theme_colors: BTreeMap<String, String>,
    /// The accents it names; the others are the default theme's.
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    pub accents: BTreeMap<String, String>,
}
