/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:27.525999
+ Revised: 	2026/12/27 23:00:18.403718
*/

//! Which of the forges' releases a copy takes.

use super::*;
use crate::verify::tests::{FILE, offer_of};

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

fn found(offer: Option<&str>, newest: Option<&str>) -> Checked {
    let offer = offer.map(|version| Offer {
        version: version.into(),
        ..offer_of(FILE).0
    });
    Checked {
        offer,
        notice: None,
        newest: newest.map(Into::into),
    }
}

#[test]
fn what_could_not_be_read_never_takes_a_known_offer_away() {
    let unread = |checked: &Checked, known| {
        let found = Found {
            checked: checked.clone(),
            unread: true,
        };
        settled(found, known)
    };
    let (nothing, unproven) = (found(None, None), found(None, Some("0.33.0")));
    let older = found(Some("0.32.0"), Some("0.33.0"));
    let known = Some("0.33.0");
    for checked in [&nothing, &unproven, &older] {
        assert_eq!(unread(checked, known), None);
    }
    let same = found(known, known);
    assert_eq!(unread(&same, known), Some(same));
    // with nothing on offer, what the other forge says is taken
    assert_eq!(unread(&nothing, None), Some(nothing.clone()));
    assert_eq!(unread(&older, None), Some(older));
    assert_eq!(unread(&unproven, None), None, "asked again soon");
    let whole = Found {
        checked: nothing.clone(),
        unread: false,
    };
    assert_eq!(settled(whole, known), Some(nothing), "it was taken back");
}

#[tokio::test]
async fn a_release_whose_proof_does_not_come_is_unread_and_one_without_it_is_not() {
    let client = client().expect("a client");
    let file = setup_name("0.33.0");
    // nobody listens there
    let asset = |ending: &str| (format!("{file}{ending}"), "https://127.0.0.1:1/".to_owned());
    let listed = ForgeRelease {
        version: "0.33.0".into(),
        prerelease: false,
        assets: ["", ".b3", ".minisig"].map(asset).into(),
    };
    let unread = first_proven(&client, vec![listed], &[]).await;
    assert!(unread.unread && unread.checked.offer.is_none());
    let without = first_proven(&client, vec![named("0.33.0", "github")], &[]).await;
    assert!(!without.unread);
    assert_eq!(without.checked.notice, Some(Notice::NoBuild));
}
