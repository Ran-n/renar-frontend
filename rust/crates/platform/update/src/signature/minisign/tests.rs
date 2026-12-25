/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:28.544650
+ Revised: 	2026/12/25 14:19:28.544650
*/

//! A signature is accepted only for its own statement, file and key.

use base64::Engine;
use base64::engine::general_purpose::STANDARD;

use super::testing::{key_pair, sign};
use super::*;
use crate::signature::hashes;

const FILE: &[u8] = b"the bytes of a release";

fn statement() -> Statement {
    Statement {
        version: "0.31.0".into(),
        file: "renar-0.31.0-arm64-v8a.apk".into(),
        blake3: hashes::of(FILE).blake3,
    }
}

/// A signature of [`FILE`] stating [`statement`], and the key that made it.
fn signed() -> (String, PublicKey) {
    let (secret, public) = key_pair(7);
    (
        sign(&secret, &hashes::of(FILE).blake2b, &statement()),
        public,
    )
}

fn with_line(text: &str, at: usize, line: &str) -> String {
    let mut lines: Vec<&str> = text.lines().collect();
    lines[at] = line;
    lines.join("\n") + "\n"
}

#[test]
fn a_release_keys_signature_of_this_file_is_accepted() {
    let (text, public) = signed();
    let (signature, key) = check_statement(&text, &statement(), &[public]).expect("accepted");
    assert_eq!(key, public);
    assert_eq!(
        signature.check_file(&key, &hashes::of(FILE).blake2b),
        Ok(())
    );
}

#[test]
fn windows_line_ends_and_the_untrusted_comment_change_nothing() {
    let (text, public) = signed();
    let windows = text.replace('\n', "\r\n");
    assert!(check_statement(&windows, &statement(), &[public]).is_ok());
    let renamed = with_line(&text, 0, "untrusted comment: anything at all");
    assert!(check_statement(&renamed, &statement(), &[public]).is_ok());
}

#[test]
fn either_trusted_key_is_enough_and_a_strangers_is_not() {
    let (text, public) = signed();
    let (_, other) = key_pair(9);
    assert!(check_statement(&text, &statement(), &[other, public]).is_ok());
    assert_eq!(
        check_statement(&text, &statement(), &[other]),
        Err(SignatureError::NotSigned("unknown key id"))
    );
}

#[test]
fn another_version_file_or_hash_is_another_release() {
    let (text, public) = signed();
    let others = [
        Statement {
            version: "0.32.0".into(),
            ..statement()
        },
        Statement {
            file: "renar-0.31.0-x86_64.apk".into(),
            ..statement()
        },
        Statement {
            blake3: hashes::of(b"other bytes").blake3,
            ..statement()
        },
    ];
    for other in others {
        let refused = check_statement(&text, &other, &[public]);
        assert!(
            matches!(refused, Err(SignatureError::OtherStatement(_))),
            "{other:?}"
        );
    }
}

#[test]
fn the_case_of_the_hash_does_not_matter() {
    let (text, public) = signed();
    let upper = Statement {
        blake3: statement().blake3.to_uppercase(),
        ..statement()
    };
    assert!(check_statement(&text, &upper, &[public]).is_ok());
}

#[test]
fn other_bytes_are_not_the_signed_file() {
    let (text, public) = signed();
    let (signature, key) = check_statement(&text, &statement(), &[public]).expect("accepted");
    let other = hashes::of(b"other bytes").blake2b;
    assert_eq!(
        signature.check_file(&key, &other),
        Err(SignatureError::OtherBytes)
    );
}

#[test]
fn a_changed_comment_or_a_comment_from_another_signature_is_not_signed() {
    let (text, public) = signed();
    let comment = format!(
        "trusted comment: {}",
        Statement {
            version: "9.9.9".into(),
            ..statement()
        }
        .comment()
    );
    let forged = with_line(&text, 2, &comment);
    let not_signed = Err(SignatureError::NotSigned(
        "the trusted comment's signature doesn't hold",
    ));
    assert_eq!(
        check_statement(&forged, &statement(), &[public]),
        not_signed
    );
    // the first line of a genuine signature of other bytes under this one's comment and its signature
    let (secret, _) = key_pair(7);
    let other = sign(&secret, &hashes::of(b"other bytes").blake2b, &statement());
    let mixed = with_line(&text, 1, other.lines().nth(1).expect("four lines"));
    assert_eq!(check_statement(&mixed, &statement(), &[public]), not_signed);
}

#[test]
fn a_changed_key_id_is_an_unknown_key() {
    let (text, public) = signed();
    let mut first = STANDARD
        .decode(text.lines().nth(1).expect("four lines"))
        .expect("base64");
    first[2] ^= 1;
    let changed = with_line(&text, 1, &STANDARD.encode(first));
    assert_eq!(
        check_statement(&changed, &statement(), &[public]),
        Err(SignatureError::NotSigned("unknown key id"))
    );
}

#[test]
fn a_malformed_signature_says_which_part_is_wrong() {
    let (text, _) = signed();
    for (text, why) in malformed(&text) {
        assert_eq!(
            Signature::parse(&text),
            Err(SignatureError::Unreadable(why.into())),
            "{why}"
        );
    }
}

/// The signature line of `text` as the legacy (not prehashed) kind.
fn legacy_line(text: &str) -> String {
    let mut first = STANDARD
        .decode(text.lines().nth(1).expect("four lines"))
        .expect("base64");
    first[1] = b'd';
    STANDARD.encode(first)
}

/// Ways to break the signature `text`, each with what parsing it must say.
fn malformed(text: &str) -> [(String, &'static str); 9] {
    [
        (String::new(), "1 lines instead of 4"),
        (
            text.lines().take(3).collect::<Vec<_>>().join("\n"),
            "3 lines instead of 4",
        ),
        (format!("{text}extra\n"), "5 lines instead of 4"),
        (
            with_line(text, 0, "signature from renar-sign"),
            "no untrusted comment line",
        ),
        (
            with_line(text, 2, "renar-release-v2 version:1"),
            "no trusted comment line",
        ),
        (
            with_line(text, 1, "not base64 !"),
            "the signature line is not base64",
        ),
        (
            with_line(text, 1, "QUJD"),
            "the signature line has the wrong length",
        ),
        (
            with_line(text, 1, &legacy_line(text)),
            "not a prehashed (ED) minisign signature",
        ),
        (
            with_line(text, 3, "QUJD"),
            "the trusted comment's signature has the wrong length",
        ),
    ]
}

#[test]
fn base64_whose_unused_bits_differ_is_refused() {
    let (text, _) = signed();
    // a 64-byte signature ends "==": four unused bits, which a canonical line leaves at zero
    let second = text.lines().nth(3).expect("four lines");
    let (body, padding) = second.split_at(second.len() - 3);
    let last = padding
        .chars()
        .next()
        .expect("a character before the padding");
    let table = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let value = table.find(last).expect("a base64 character");
    let twin = table.chars().nth(value | 1).filter(|twin| *twin != last);
    let twin = twin.unwrap_or_else(|| table.chars().nth(value | 2).expect("in the table"));
    let changed = with_line(&text, 3, &format!("{body}{twin}=="));
    let refused = Signature::parse(&changed);
    assert!(
        matches!(refused, Err(SignatureError::Unreadable(_))),
        "{refused:?}"
    );
}
