/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:27.395007
+ Revised: 	2026/12/25 14:19:27.395007
*/

//! Which release a phone is offered.

use super::*;
use crate::signature::hashes;
use crate::signature::minisign::testing::{key_pair, sign};

const APK: &[u8] = b"an android file";

fn device(abi: Abi) -> Device {
    Device {
        version: "0.30.0".into(),
        abi,
        installed_build: crate::version::build_number("0.30.0", abi),
    }
}

/// The server's record of `version` for `abi`, signed with the test key, which is returned beside it.
fn record(version: &str, abi: Abi) -> (AppRelease, PublicKey) {
    let (secret, public) = key_pair(3);
    let digests = hashes::of(APK);
    let statement = Statement {
        version: version.into(),
        file: apk_name(version, abi),
        blake3: digests.blake3.clone(),
    };
    let release = AppRelease {
        id: 7,
        platform: abi.platform(),
        version: version.into(),
        size_bytes: i64::try_from(APK.len()).expect("small"),
        sha256: digests.sha256,
        blake3: digests.blake3,
        notes: Some("Faster screens.".into()),
        signature: Some(sign(&secret, &digests.blake2b, &statement)),
        download_url: "/app-releases/7/download".into(),
        ..AppRelease::default()
    };
    (release, public)
}

#[test]
fn a_newer_signed_release_for_this_cpu_is_offered_with_its_notes() {
    let (release, key) = record("0.31.0", Abi::Arm64);
    let found = judge(Some(&release), &device(Abi::Arm64), &[key]);
    let offer = found.offer.expect("offered");
    assert_eq!(offer.file, "renar-0.31.0-arm64-v8a.apk");
    assert_eq!(offer.size, Some(APK.len() as u64));
    assert_eq!(offer.notes.as_deref(), Some("Faster screens."));
    assert_eq!(found.notice, None);
}

#[test]
fn the_same_or_an_older_version_and_no_release_offer_nothing() {
    let phone = device(Abi::Arm64);
    for version in ["0.30.0", "0.29.9", "not a version"] {
        let (release, key) = record(version, Abi::Arm64);
        assert_eq!(
            judge(Some(&release), &phone, &[key]),
            Checked::default(),
            "{version}"
        );
    }
    assert_eq!(judge(None, &phone, &[]), Checked::default());
}

#[test]
fn another_cpus_file_is_never_taken_for_this_one() {
    // the server answers the arm64 question with the x86_64 record: its signature names another file
    let (release, key) = record("0.31.0", Abi::X86_64);
    let found = judge(Some(&release), &device(Abi::Arm64), &[key]);
    assert_eq!(found.offer, None);
    assert_eq!(found.newest.as_deref(), Some("0.31.0"));
}

#[test]
fn a_release_nobody_signed_or_a_stranger_signed_is_not_offered() {
    let (release, key) = record("0.31.0", Abi::Arm64);
    let (_, stranger) = key_pair(9);
    assert_eq!(
        judge(Some(&release), &device(Abi::Arm64), &[stranger]).offer,
        None
    );
    let unsigned = AppRelease {
        signature: None,
        ..release
    };
    assert_eq!(
        judge(Some(&unsigned), &device(Abi::Arm64), &[key]).offer,
        None
    );
}

#[test]
fn a_signature_for_another_hash_than_the_announced_one_is_not_offered() {
    let (release, key) = record("0.31.0", Abi::Arm64);
    let other = AppRelease {
        blake3: hashes::of(b"other").blake3,
        ..release
    };
    assert_eq!(judge(Some(&other), &device(Abi::Arm64), &[key]).offer, None);
}

#[test]
fn a_release_that_may_not_be_downloaded_says_why() {
    let (release, key) = record("0.31.0", Abi::Arm64);
    let big = AppRelease {
        size_bytes: (200 << 20) + 1,
        ..release.clone()
    };
    let found = judge(Some(&big), &device(Abi::Arm64), &[key]);
    assert_eq!(
        (found.offer, found.notice),
        (None, Some(Notice::ReleaseTooLarge))
    );
    let plain = AppRelease {
        download_url: "http://files.example/renar.apk".into(),
        ..release
    };
    let found = judge(Some(&plain), &device(Abi::Arm64), &[key]);
    assert_eq!(
        (found.offer, found.notice),
        (None, Some(Notice::ReleaseNotHttps))
    );
}

#[test]
fn the_released_app_is_followed_on_every_cpu() {
    // 0.30.0 was released as build 4000, 5000 and 7000: the next version's file is numbered over each
    for abi in Abi::ALL {
        let (release, key) = record("0.31.0", abi);
        assert!(
            judge(Some(&release), &device(abi), &[key]).offer.is_some(),
            "{abi:?}"
        );
    }
}

#[test]
fn a_file_android_would_refuse_as_older_is_not_offered() {
    let (release, key) = record("0.31.0", Abi::Arm64);
    let ahead = Device {
        installed_build: Some(9000),
        ..device(Abi::Arm64)
    };
    assert_eq!(judge(Some(&release), &ahead, &[key]).offer, None);
    let unknown = Device {
        installed_build: None,
        ..device(Abi::Arm64)
    };
    assert!(judge(Some(&release), &unknown, &[key]).offer.is_some());
}
