/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:28.388477
+ Revised: 	2026/12/25 14:19:28.388477
*/

//! The release keys, and the proof every update carries: a signature in minisign's format over the file's
//! BLAKE2b-512 hash, whose trusted comment states the version, the file's name and its BLAKE3 hash ([`minisign`]);
//! every hash of a file in one pass ([`hashes`]).
//!
//! Two public keys are built in ([`RELEASE_KEYS`]): the first signs every release, the second is the backup, kept
//! apart, for a lost or stolen first one. A key's ID is the first 8 bytes of the BLAKE3 hash of the key. It proves
//! nothing, since anyone can copy it; only the signatures do.

pub mod hashes;
pub mod minisign;

use base64::Engine;
use base64::engine::general_purpose::STANDARD;
use ed25519_dalek::VerifyingKey;

/// The release public keys, hex, the signing key first, then the backup: the released app's own.
pub const RELEASE_KEYS: [&str; 2] = [
    "25cc8125516864b17c6b42e1d9263d58ac6af40cf1d60b4a058c9f6a19d90210",
    "4a79bad40629ec6a9e4a1cf5294ddc09af911095fc18db0c071b1423615f2906",
];

/// A key that can't be used, and why.
#[derive(Debug, Clone, PartialEq, Eq, thiserror::Error)]
pub enum KeyError {
    /// Not 64 hex digits (32 bytes).
    #[error("a key is 64 hex digits; this one isn't")]
    NotHex,
    /// 32 bytes that aren't an Ed25519 public key.
    #[error("not an Ed25519 public key")]
    NotAKey,
}

/// A public key the updater trusts.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct PublicKey(pub VerifyingKey);

impl PublicKey {
    /// The key from its hex form (what [`RELEASE_KEYS`] holds).
    ///
    /// # Errors
    /// [`KeyError`] when `text` isn't 64 hex digits of an Ed25519 key.
    pub fn from_hex(text: &str) -> Result<Self, KeyError> {
        let bytes: [u8; 32] = from_hex(text.trim())
            .and_then(|bytes| bytes.try_into().ok())
            .ok_or(KeyError::NotHex)?;
        VerifyingKey::from_bytes(&bytes)
            .map(Self)
            .map_err(|_| KeyError::NotAKey)
    }

    /// The first 8 bytes of the BLAKE3 hash of the key.
    #[must_use]
    pub fn id(&self) -> [u8; 8] {
        let hash = blake3::hash(self.0.as_bytes());
        let mut id = [0; 8];
        id.copy_from_slice(&hash.as_bytes()[..8]);
        id
    }

    /// minisign's form: base64 of "Ed", the key ID and the key (what `minisign -P` takes).
    #[must_use]
    pub fn to_minisign(&self) -> String {
        let mut bytes = b"Ed".to_vec();
        bytes.extend_from_slice(&self.id());
        bytes.extend_from_slice(self.0.as_bytes());
        STANDARD.encode(bytes)
    }
}

/// The keys compiled into the app, and no other.
///
/// # Errors
/// [`KeyError`] when a built-in key is malformed (a test checks they never are).
pub fn built_in_keys() -> Result<Vec<PublicKey>, KeyError> {
    RELEASE_KEYS
        .iter()
        .map(|key| PublicKey::from_hex(key))
        .collect()
}

/// Lowercase hex of `bytes`.
#[must_use]
pub fn to_hex(bytes: &[u8]) -> String {
    use std::fmt::Write;
    bytes
        .iter()
        .fold(String::with_capacity(bytes.len() * 2), |mut out, byte| {
            let _ = write!(out, "{byte:02x}");
            out
        })
}

/// The bytes of hex `text` (either case), or `None` when it isn't hex.
#[must_use]
pub fn from_hex(text: &str) -> Option<Vec<u8>> {
    if !text.len().is_multiple_of(2) || !text.bytes().all(|byte| byte.is_ascii_hexdigit()) {
        return None;
    }
    (0..text.len())
        .step_by(2)
        .map(|at| u8::from_str_radix(&text[at..at + 2], 16).ok())
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The key IDs the released app holds beside its keys.
    const RELEASED_IDS: [&str; 2] = ["886bbd6c1e7f04b6", "ce68f14070d8ea1f"];

    #[test]
    fn the_built_in_keys_are_two_different_valid_keys() {
        let keys = built_in_keys().expect("the built-in keys are valid");
        assert_eq!(keys.len(), 2);
        assert_ne!(keys[0], keys[1]);
    }

    #[test]
    fn the_key_ids_are_the_ones_the_released_app_signs_with() {
        let keys = built_in_keys().expect("the built-in keys are valid");
        for (key, id) in keys.iter().zip(RELEASED_IDS) {
            assert_eq!(to_hex(&key.id()), id);
        }
    }

    #[test]
    fn a_key_in_minisigns_form_is_56_characters_starting_rw() {
        let key = built_in_keys().expect("the built-in keys are valid")[0];
        let form = key.to_minisign();
        assert_eq!(form.len(), 56);
        assert!(form.starts_with("RW"), "{form}");
    }

    #[test]
    fn a_malformed_key_is_named() {
        assert_eq!(PublicKey::from_hex("abc"), Err(KeyError::NotHex));
        assert_eq!(PublicKey::from_hex(&"zz".repeat(32)), Err(KeyError::NotHex));
        assert_eq!(PublicKey::from_hex(&"é".repeat(32)), Err(KeyError::NotHex));
    }

    #[test]
    fn hex_reads_back_what_it_wrote() {
        assert_eq!(from_hex(&to_hex(&[0, 15, 255])), Some(vec![0, 15, 255]));
        assert_eq!(from_hex("0F"), Some(vec![15]));
    }
}
