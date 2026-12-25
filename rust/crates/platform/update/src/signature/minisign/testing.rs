/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:28.504109
+ Revised: 	2026/12/25 14:19:28.504109
*/

//! Signing, which only the tests do here: releases are signed by the release tool.

use ed25519_dalek::{Signer, SigningKey};

use super::{PREHASHED, PublicKey, STANDARD, Statement, TRUSTED, UNTRUSTED};
use base64::Engine;

/// A key pair made from `seed`, never a release key.
pub(crate) fn key_pair(seed: u8) -> (SigningKey, PublicKey) {
    let secret = SigningKey::from_bytes(&[seed; 32]);
    let public = PublicKey(secret.verifying_key());
    (secret, public)
}

/// The signature file for a file whose BLAKE2b-512 hash is `blake2b`, stating `statement`.
pub(crate) fn sign(secret: &SigningKey, blake2b: &[u8; 64], statement: &Statement) -> String {
    let comment = statement.comment();
    let file_signature = secret.sign(blake2b).to_bytes();
    let mut first = PREHASHED.to_vec();
    first.extend_from_slice(&PublicKey(secret.verifying_key()).id());
    first.extend_from_slice(&file_signature);
    let mut message = file_signature.to_vec();
    message.extend_from_slice(comment.as_bytes());
    let second = secret.sign(&message).to_bytes();
    format!(
        "{UNTRUSTED}signature from renar-sign\n{}\n{TRUSTED}{comment}\n{}\n",
        STANDARD.encode(first),
        STANDARD.encode(second)
    )
}
