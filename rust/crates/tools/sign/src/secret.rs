/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:29:08.539061
+ Revised: 	2026/12/25 13:29:08.539061
*/

//! The secret key: 32 bytes, kept as one line of hex. No message ever carries it.

use std::fs::File;
use std::io::{IsTerminal, Read, Write};
use std::path::Path;

use ed25519_dalek::{Signer, SigningKey};
use renar_platform_update::signature::{PublicKey, from_hex, to_hex};

use crate::signing::Problem;

/// A release's secret key.
pub struct Secret(SigningKey);

impl Secret {
    /// Makes a new key and writes it to `path`, which must not exist yet.
    pub fn create(path: &Path) -> Result<Self, Problem> {
        let mut bytes = [0; 32];
        getrandom::fill(&mut bytes).map_err(|_| Problem::NoRandomness)?;
        if let Some(folder) = path.parent() {
            std::fs::create_dir_all(folder).map_err(|why| Problem::file(folder, why))?;
        }
        let mut file = File::create_new(path).map_err(|why| match why.kind() {
            std::io::ErrorKind::AlreadyExists => Problem::KeyExists(path.to_owned()),
            _ => Problem::file(path, why),
        })?;
        writeln!(file, "{}", to_hex(&bytes)).map_err(|why| Problem::file(path, why))?;
        Ok(Self(SigningKey::from_bytes(&bytes)))
    }

    /// The key in the file `source`, or piped into standard input for `-`.
    pub fn read(source: &str) -> Result<Self, Problem> {
        if source != "-" {
            let path = Path::new(source);
            let text = std::fs::read_to_string(path).map_err(|why| Problem::file(path, why))?;
            return Self::parse(&text);
        }
        let mut input = std::io::stdin();
        if input.is_terminal() {
            // typed here, it would stay on the screen
            return Err(Problem::NotPiped);
        }
        let mut text = String::new();
        input
            .read_to_string(&mut text)
            .map_err(|_| Problem::NotHex)?;
        Self::parse(&text)
    }

    /// The key in its one line of hex.
    pub fn parse(text: &str) -> Result<Self, Problem> {
        let bytes = from_hex(text.trim()).ok_or(Problem::NotHex)?;
        let length = bytes.len();
        let bytes: [u8; 32] = bytes.try_into().map_err(|_| Problem::WrongLength(length))?;
        Ok(Self(SigningKey::from_bytes(&bytes)))
    }

    /// The public key that checks what this one signs.
    pub fn public(&self) -> PublicKey {
        PublicKey(self.0.verifying_key())
    }

    /// The signature of `bytes`.
    pub fn sign(&self, bytes: &[u8]) -> [u8; 64] {
        self.0.sign(bytes).to_bytes()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_new_key_reads_back_and_is_never_overwritten() {
        let folder = tempfile::tempdir().expect("a scratch folder");
        let path = folder.path().join("keys").join("test.key");
        let made = Secret::create(&path).expect("made");
        let read = Secret::read(path.to_str().expect("a plain path")).expect("read");
        assert_eq!(made.public(), read.public());
        assert!(matches!(Secret::create(&path), Err(Problem::KeyExists(_))));
        let kept = Secret::read(path.to_str().expect("a plain path")).expect("read");
        assert_eq!(kept.public(), made.public());
    }

    #[test]
    fn a_bad_key_is_named_without_being_shown() {
        let not_hex = Secret::parse("zz").err().expect("refused");
        assert_eq!(not_hex.to_string(), "the secret key is not hex");
        let short = Secret::parse(&"ab".repeat(31)).err().expect("refused");
        assert_eq!(short.to_string(), "the secret key must be 32 bytes, got 31");
    }
}
