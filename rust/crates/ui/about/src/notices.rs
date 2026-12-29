/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:26.806865
+ Revised: 	2026/12/29 01:20:03.359659
*/

//! Every package in the app and its license, as `scripts/app_licenses.py` wrote them when the app was packaged. A build
//! without that list has an empty one.

use serde::Deserialize;

const NOTICES: &str = include_str!(concat!(env!("OUT_DIR"), "/licenses.json"));

/// Every package, and each text once: many share one.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct Notices {
    /// In the order of their names.
    pub packages: Vec<Package>,
    texts: Vec<String>,
}

/// A package.
#[derive(Debug, Clone, PartialEq, Eq, Deserialize)]
pub struct Package {
    /// Its name.
    pub name: String,
    /// Its version; empty when it has none.
    pub version: String,
    /// Its license's short name; empty when it doesn't say.
    pub license: String,
    /// Which texts are its own.
    texts: Vec<usize>,
}

impl Notices {
    /// Reads them all, which takes a while.
    pub fn read() -> Result<Self, serde_json::Error> {
        serde_json::from_str(NOTICES)
    }

    /// The whole notice of `package`.
    pub fn text(&self, package: &Package) -> String {
        let texts = package
            .texts
            .iter()
            .filter_map(|text| self.texts.get(*text));
        texts.map(String::as_str).collect::<Vec<_>>().join("\n\n\n")
    }
}

#[cfg(test)]
mod tests {
    use super::Notices;

    #[test]
    fn every_package_comes_with_its_text() {
        let notices = Notices::read().expect("the list is written by a script");
        let has_dioxus = notices
            .packages
            .iter()
            .any(|package| package.name == "dioxus");
        // packaging writes the list; a build without it has none to check
        assert!(has_dioxus || notices.packages.is_empty());
        for package in &notices.packages {
            assert!(!notices.text(package).is_empty(), "{}", package.name);
            assert!(!package.license.is_empty(), "{}", package.name);
        }
    }
}
