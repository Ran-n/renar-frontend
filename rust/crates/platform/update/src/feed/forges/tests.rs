/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:27.525999
+ Revised: 	2026/12/25 14:19:27.525999
*/

//! Which of the forges' releases a copy takes.

use super::*;

/// A final release.
fn named(version: &str, source: &str) -> ForgeRelease {
    ForgeRelease {
        version: version.into(),
        prerelease: false,
        assets: vec![("from".into(), source.into())],
    }
}

/// A release that isn't final.
fn prerelease(version: &str, source: &str) -> ForgeRelease {
    ForgeRelease {
        prerelease: true,
        ..named(version, source)
    }
}

#[test]
fn the_newest_final_release_comes_first_and_a_tie_keeps_the_forges_order() {
    let releases = vec![
        named("0.31.0", "github"),
        named("0.32.0", "gitlab"),
        prerelease("0.33.0", "gitlab"),
        named("0.32.0", "later"),
        named("0.30.0", "old"),
    ];
    let newer = offered(releases, "0.30.0");
    let order: Vec<_> = newer
        .iter()
        .map(|release| (release.version.as_str(), release.asset("from")))
        .collect();
    assert_eq!(
        order,
        [
            ("0.32.0", Some("gitlab")),
            ("0.32.0", Some("later")),
            ("0.31.0", Some("github"))
        ]
    );
}

#[test]
fn nothing_newer_offers_nothing() {
    assert!(offered(vec![named("0.30.0", "github")], "0.30.0").is_empty());
    assert!(offered(vec![named("nightly", "github")], "0.30.0").is_empty());
}
