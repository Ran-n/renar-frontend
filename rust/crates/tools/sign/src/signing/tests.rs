/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:29:08.585715
+ Revised: 	2026/12/25 13:29:08.585715
*/

//! What the tool signs, the app's own checks accept, and nothing else.

use super::*;

const NAME: &str = "renar-1.2.3-arm64-v8a.apk";

/// A key made for these tests, a different one per digit.
fn key(digit: char) -> Secret {
    Secret::parse(&digit.to_string().repeat(64)).expect("64 hex digits")
}

fn release(version: &str) -> Release {
    Release {
        version: version.into(),
        keys: vec![key('7').public()],
    }
}

/// A scratch folder and a release file in it.
fn asset() -> (tempfile::TempDir, PathBuf) {
    let folder = tempfile::tempdir().expect("a scratch folder");
    let file = folder.path().join(NAME);
    std::fs::write(&file, b"the bytes of a release").expect("written");
    (folder, file)
}

#[test]
fn a_signed_file_passes_both_checks_the_app_makes() {
    let (_folder, file) = asset();
    release("1.2.3").sign(&key('7'), &file).expect("signed");
    release("1.2.3").verify(&file).expect("accepted");
    let text = std::fs::read_to_string(signature_file(&file)).expect("read");
    assert_eq!(text.lines().count(), 4);
    let stated = format!("\ntrusted comment: renar-release-v2 version:1.2.3 file:{NAME} blake3:");
    assert!(text.contains(&stated), "{text}");
}

#[test]
fn changed_bytes_are_refused() {
    let (_folder, file) = asset();
    release("1.2.3").sign(&key('7'), &file).expect("signed");
    std::fs::write(&file, b"other bytes").expect("written");
    assert!(matches!(
        release("1.2.3").verify(&file),
        Err(Problem::Signature(_))
    ));
}

#[test]
fn a_file_of_another_version_is_neither_signed_nor_accepted() {
    let (_folder, file) = asset();
    let refused = release("1.2.4").sign(&key('7'), &file);
    assert!(matches!(refused, Err(Problem::OtherName { .. })));
    assert!(!signature_file(&file).exists());
    release("1.2.3").sign(&key('7'), &file).expect("signed");
    assert!(matches!(
        release("1.2.4").verify(&file),
        Err(Problem::Signature(SignatureError::OtherStatement(_)))
    ));
}

#[test]
fn a_key_the_app_does_not_trust_signs_nothing() {
    let (_folder, file) = asset();
    let refused = release("1.2.3").sign(&key('9'), &file);
    assert!(matches!(refused, Err(Problem::NotTrusted)));
    assert!(!signature_file(&file).exists());
}

#[test]
fn a_file_without_a_signature_names_the_missing_one() {
    let (_folder, file) = asset();
    let missing = release("1.2.3").verify(&file).expect_err("no signature");
    assert!(missing.to_string().contains(".minisig"), "{missing}");
}
