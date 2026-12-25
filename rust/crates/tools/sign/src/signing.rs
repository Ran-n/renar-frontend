/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:29:08.632891
+ Revised: 	2026/12/25 13:29:08.632891
*/

//! Signing a release's files, and checking them as the app does.

use std::path::{Path, PathBuf};

use base64::Engine;
use base64::engine::general_purpose::STANDARD;
use renar_platform_update::signature::hashes::{self, Digests};
use renar_platform_update::signature::minisign::{SignatureError, Statement, check_statement};
use renar_platform_update::signature::{KeyError, PublicKey};

use crate::secret::Secret;

/// Why nothing was signed, or what a check found.
#[derive(Debug, thiserror::Error)]
pub enum Problem {
    /// The command line isn't one of the tool's; holds how to use it.
    #[error("{0}")]
    Usage(&'static str),
    /// A file couldn't be read or written.
    #[error("{0}: {1}")]
    File(PathBuf, std::io::Error),
    /// A new key would have replaced this file.
    #[error("{0} exists; refusing to overwrite a key")]
    KeyExists(PathBuf),
    /// The system gave no random bytes for a new key.
    #[error("the system gave no random bytes for a key")]
    NoRandomness,
    /// `-` was given with nothing piped in.
    #[error("pipe the secret key into standard input; typed here it would stay on the screen")]
    NotPiped,
    /// The secret key isn't hex.
    #[error("the secret key is not hex")]
    NotHex,
    /// The secret key has this many bytes instead of 32.
    #[error("the secret key must be 32 bytes, got {0}")]
    WrongLength(usize),
    /// The secret key's public half isn't built into the app.
    #[error("this secret key is not one of the app's built-in release keys")]
    NotTrusted,
    /// The file `name` isn't named as one of `version`'s.
    #[error("{name}: an asset of {version} is named renar-{version}-…")]
    OtherName {
        /// The file's name.
        name: String,
        /// This checkout's version.
        version: String,
    },
    /// A key built into the app is malformed.
    #[error(transparent)]
    Key(#[from] KeyError),
    /// The signature doesn't prove the file.
    #[error(transparent)]
    Signature(#[from] SignatureError),
    /// This many files failed the check, each already named.
    #[error("{0} of the files failed the check")]
    Failed(usize),
}

impl Problem {
    /// `why` the file at `path` couldn't be read or written.
    pub fn file(path: &Path, why: std::io::Error) -> Self {
        Self::File(path.to_owned(), why)
    }
}

/// What files are signed as and checked against.
pub struct Release {
    /// The version every signature states.
    pub version: String,
    /// The public keys the app trusts.
    pub keys: Vec<PublicKey>,
}

impl Release {
    /// Writes `<file>.minisig`, stating this version, the file's name and its hash.
    pub fn sign(&self, secret: &Secret, file: &Path) -> Result<(), Problem> {
        let name = name_of(file);
        if !name.starts_with(&format!("renar-{}-", self.version)) {
            return Err(Problem::OtherName {
                name,
                version: self.version.clone(),
            });
        }
        if !self.keys.contains(&secret.public()) {
            return Err(Problem::NotTrusted);
        }
        let digests = digests_of(file)?;
        let beside = signature_file(file);
        let text = written(secret, &digests.blake2b, &self.statement(file, &digests));
        std::fs::write(&beside, text).map_err(|why| Problem::file(&beside, why))
    }

    /// Makes both checks the app makes on `<file>.minisig`: what it states, then the file's own bytes.
    pub fn verify(&self, file: &Path) -> Result<(), Problem> {
        let beside = signature_file(file);
        let text = std::fs::read_to_string(&beside).map_err(|why| Problem::file(&beside, why))?;
        let digests = digests_of(file)?;
        let (signature, key) = check_statement(&text, &self.statement(file, &digests), &self.keys)?;
        signature.check_file(&key, &digests.blake2b)?;
        Ok(())
    }

    fn statement(&self, file: &Path, digests: &Digests) -> Statement {
        Statement {
            version: self.version.clone(),
            file: name_of(file),
            blake3: digests.blake3.clone(),
        }
    }
}

fn name_of(file: &Path) -> String {
    file.file_name()
        .map(|name| name.to_string_lossy().into_owned())
        .unwrap_or_default()
}

fn signature_file(file: &Path) -> PathBuf {
    let mut name = file.as_os_str().to_owned();
    name.push(".minisig");
    name.into()
}

fn digests_of(file: &Path) -> Result<Digests, Problem> {
    hashes::of_file(file).map_err(|why| Problem::file(file, why))
}

/// The signature file's text: minisign's four lines.
fn written(secret: &Secret, blake2b: &[u8; 64], statement: &Statement) -> String {
    let file_signature = secret.sign(blake2b);
    let mut first = b"ED".to_vec();
    first.extend_from_slice(&secret.public().id());
    first.extend_from_slice(&file_signature);
    let comment = statement.comment();
    let mut stated = file_signature.to_vec();
    stated.extend_from_slice(comment.as_bytes());
    format!(
        "untrusted comment: signature from renar-sign\n{}\ntrusted comment: {comment}\n{}\n",
        STANDARD.encode(first),
        STANDARD.encode(secret.sign(&stated))
    )
}

#[cfg(test)]
mod tests;
