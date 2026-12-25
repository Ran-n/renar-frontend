/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:32.902703
+ Revised: 	2026/12/25 02:50:32.902703
*/

//! Renar's own license, as the repository has it.

/// The whole text.
pub const LICENSE: &str = include_str!("../../../../../LICENSE");

/// The license's name and version.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct License {
    /// Its first line.
    pub name: &'static str,
    /// The number after "Version".
    pub version: &'static str,
}

/// The name and version `text` starts with, or `None` when it has no "Version" line.
fn read(text: &'static str) -> Option<License> {
    let mut lines = text.lines().map(str::trim).filter(|line| !line.is_empty());
    let name = lines.next()?;
    let mut pairs = lines.filter_map(|line| line.split_once(' '));
    let version = pairs.find_map(|(word, rest)| (word == "Version").then_some(rest))?;
    Some(License { name, version })
}

/// Renar's license.
#[must_use]
pub fn license() -> Option<License> {
    read(LICENSE)
}

#[cfg(test)]
mod tests {
    use super::{License, license, read};

    #[test]
    fn the_license_is_named_with_its_version() {
        let found = license().expect("the repository's license says its version");
        assert!(found.name.starts_with("PayBack License"), "{found:?}");
        assert!(
            found
                .version
                .starts_with(|digit: char| digit.is_ascii_digit())
        );
        let made_up = read("\n Some License \n\nVersion 1.2\nText");
        assert_eq!(
            made_up,
            Some(License {
                name: "Some License",
                version: "1.2"
            })
        );
        assert_eq!(read("Some License"), None);
    }
}
