/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:28.465437
+ Revised: 	2026/12/25 14:19:28.465437
*/

//! Signatures in minisign's format (<https://jedisct1.github.io/minisign/>), so anyone can check a download with
//! `minisign -Vm <file> -P <key>`. Only the prehashed mode (`ED`: the file's BLAKE2b-512 hash is signed) is read.
//!
//! ```text
//! untrusted comment: signature from renar-sign
//! <base64 of "ED" + key ID + Ed25519 signature of the file's BLAKE2b-512 hash>
//! trusted comment: renar-release-v2 version:<version> file:<file name> blake3:<BLAKE3 hash>
//! <base64 of the Ed25519 signature of (the first signature + the trusted comment)>
//! ```
//!
//! The trusted comment is the release statement: signing the version and the name as well as the hash means a
//! genuine older build, or another CPU's, can't be served as the one offered.

use base64::Engine;
use base64::engine::general_purpose::STANDARD;
use ed25519_dalek::Signature as Ed25519;

use super::PublicKey;

const UNTRUSTED: &str = "untrusted comment: ";
const TRUSTED: &str = "trusted comment: ";
const PREHASHED: &[u8; 2] = b"ED";
/// "ED", the key ID and the signature.
const FIRST_LINE_BYTES: usize = 2 + 8 + 64;

/// What the statement starts with: the app and the format's version.
pub const STATEMENT_TAG: &str = "renar-release-v2";

/// What a release file's signature states about it.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Statement {
    /// The release version, e.g. `0.31.0`.
    pub version: String,
    /// The file's name, e.g. `renar-0.31.0-arm64-v8a.apk`.
    pub file: String,
    /// The file's BLAKE3 hash, hex.
    pub blake3: String,
}

impl Statement {
    /// The trusted comment's text.
    #[must_use]
    pub fn comment(&self) -> String {
        let blake3 = self.blake3.to_lowercase();
        format!(
            "{STATEMENT_TAG} version:{} file:{} blake3:{blake3}",
            self.version, self.file
        )
    }
}

/// Why a signature was refused, in words fit for the log.
#[derive(Debug, Clone, PartialEq, Eq, thiserror::Error)]
pub enum SignatureError {
    /// Not a prehashed minisign signature (the reason says which part).
    #[error("unreadable signature: {0}")]
    Unreadable(String),
    /// Well formed, but by no trusted key.
    #[error("not signed with a release key: {0}")]
    NotSigned(&'static str),
    /// Signed, but about another version, file or hash.
    #[error("the signature is for another release: {0:?}")]
    OtherStatement(String),
    /// The downloaded bytes aren't the ones signed.
    #[error("the downloaded file is not the signed one")]
    OtherBytes,
}

/// A parsed signature file.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Signature {
    /// The signing key's ID.
    pub key_id: [u8; 8],
    /// The signature of the file's BLAKE2b-512 hash.
    pub file_signature: [u8; 64],
    /// The trusted comment's text.
    pub comment: String,
    /// The signature of `file_signature` + `comment`.
    pub comment_signature: [u8; 64],
}

fn unreadable(why: impl Into<String>) -> SignatureError {
    SignatureError::Unreadable(why.into())
}

/// The bytes of a base64 line, which must be the one way to write them: a line whose unused bits differ decodes to
/// the same bytes, so a signature file is accepted only as it was written.
fn decode(line: &str, what: &str) -> Result<Vec<u8>, SignatureError> {
    let line = line.trim();
    let bytes = STANDARD
        .decode(line)
        .map_err(|_| unreadable(format!("{what} is not base64")))?;
    if STANDARD.encode(&bytes) != line {
        return Err(unreadable(format!("{what} is not in canonical base64")));
    }
    Ok(bytes)
}

impl Signature {
    /// Reads a signature file: four lines, ended by `\n` or `\r\n`.
    ///
    /// # Errors
    /// [`SignatureError::Unreadable`] naming the part that is wrong.
    pub fn parse(text: &str) -> Result<Self, SignatureError> {
        let text = text.replace("\r\n", "\n");
        let lines: Vec<&str> = text.trim_matches('\n').split('\n').collect();
        let [untrusted, first, trusted, second] = lines[..] else {
            return Err(unreadable(format!("{} lines instead of 4", lines.len())));
        };
        if !untrusted.starts_with(UNTRUSTED) {
            return Err(unreadable("no untrusted comment line"));
        }
        let comment = trusted
            .strip_prefix(TRUSTED)
            .ok_or_else(|| unreadable("no trusted comment line"))?;
        let first = decode(first, "the signature line")?;
        if first.len() != FIRST_LINE_BYTES {
            return Err(unreadable("the signature line has the wrong length"));
        }
        if &first[..2] != PREHASHED {
            return Err(unreadable("not a prehashed (ED) minisign signature"));
        }
        let wrong_length = |_| unreadable("the trusted comment's signature has the wrong length");
        Ok(Self {
            key_id: first[2..10]
                .try_into()
                .map_err(|_| unreadable("no key ID"))?,
            file_signature: first[10..]
                .try_into()
                .map_err(|_| unreadable("no signature"))?,
            comment: comment.to_owned(),
            comment_signature: decode(second, "the trusted comment's signature")?
                .try_into()
                .map_err(wrong_length)?,
        })
    }

    /// The trusted key that made it, once its comment signature holds and its comment is `expected`'s: checked
    /// before a byte of the file is fetched.
    ///
    /// # Errors
    /// [`SignatureError::NotSigned`] when no trusted key with its ID signed it, [`SignatureError::OtherStatement`]
    /// when it states another version, file or hash.
    pub fn accept(
        &self,
        keys: &[PublicKey],
        expected: &Statement,
    ) -> Result<PublicKey, SignatureError> {
        let mut known = keys.iter().filter(|key| key.id() == self.key_id).peekable();
        if known.peek().is_none() {
            return Err(SignatureError::NotSigned("unknown key id"));
        }
        let mut signed = self.file_signature.to_vec();
        signed.extend_from_slice(self.comment.as_bytes());
        let comment_signature = Ed25519::from_bytes(&self.comment_signature);
        let key = known
            .find(|key| key.0.verify_strict(&signed, &comment_signature).is_ok())
            .ok_or(SignatureError::NotSigned(
                "the trusted comment's signature doesn't hold",
            ))?;
        if self.comment != expected.comment() {
            return Err(SignatureError::OtherStatement(self.comment.clone()));
        }
        Ok(*key)
    }

    /// Whether the file's signature holds for the BLAKE2b-512 hash of the bytes received: checked after the download.
    ///
    /// # Errors
    /// [`SignatureError::OtherBytes`] when it doesn't.
    pub fn check_file(&self, key: &PublicKey, blake2b: &[u8; 64]) -> Result<(), SignatureError> {
        key.0
            .verify_strict(blake2b, &Ed25519::from_bytes(&self.file_signature))
            .map_err(|_| SignatureError::OtherBytes)
    }
}

/// The trusted key behind the signature `text`, once it states `expected`.
///
/// # Errors
/// [`SignatureError`] when it can't be read, isn't by one of `keys`, or states something else.
pub fn check_statement(
    text: &str,
    expected: &Statement,
    keys: &[PublicKey],
) -> Result<(Signature, PublicKey), SignatureError> {
    let signature = Signature::parse(text)?;
    let key = signature.accept(keys, expected)?;
    Ok((signature, key))
}

#[cfg(test)]
pub(crate) mod testing;
#[cfg(test)]
mod tests;
