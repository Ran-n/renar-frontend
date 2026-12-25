/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:28.427401
+ Revised: 	2026/12/25 14:19:28.427401
*/

//! Every hash a release file is checked by, in one pass over it: SHA-256 (what the server announces), BLAKE3 (the
//! trusted comment and a forge's `.b3`) and BLAKE2b-512 (what minisign's prehashed signature signs).

use std::fs::File;
use std::io::Read;
use std::path::Path;

use blake2::{Blake2b512, Digest};
use sha2::Sha256;

use super::to_hex;

/// Bytes read per step: a release is tens of megabytes and is never held in memory whole.
const CHUNK: usize = 64 << 10;

/// Feeds bytes to the three hashes at once.
#[derive(Default)]
pub struct Hashes {
    sha256: Sha256,
    blake3: blake3::Hasher,
    blake2b: Blake2b512,
}

/// The finished hashes.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Digests {
    /// SHA-256, lowercase hex.
    pub sha256: String,
    /// BLAKE3, lowercase hex.
    pub blake3: String,
    /// BLAKE2b-512.
    pub blake2b: [u8; 64],
}

impl Hashes {
    /// Adds `bytes` to each.
    pub fn update(&mut self, bytes: &[u8]) {
        self.sha256.update(bytes);
        self.blake3.update(bytes);
        self.blake2b.update(bytes);
    }

    /// The hashes of everything fed.
    #[must_use]
    pub fn finish(self) -> Digests {
        Digests {
            sha256: to_hex(&self.sha256.finalize()),
            blake3: self.blake3.finalize().to_hex().to_string(),
            blake2b: self.blake2b.finalize().into(),
        }
    }
}

/// The hashes of `bytes`.
#[must_use]
pub fn of(bytes: &[u8]) -> Digests {
    let mut hashes = Hashes::default();
    hashes.update(bytes);
    hashes.finish()
}

/// The hashes of the file at `path`, read in chunks.
///
/// # Errors
/// The file couldn't be read.
pub fn of_file(path: &Path) -> std::io::Result<Digests> {
    let mut file = File::open(path)?;
    let mut hashes = Hashes::default();
    let mut buffer = vec![0u8; CHUNK];
    loop {
        let read = file.read(&mut buffer)?;
        if read == 0 {
            return Ok(hashes.finish());
        }
        hashes.update(&buffer[..read]);
    }
}

/// The hash in a `.b3` file: the first word of its text, which must be 64 hex digits (either case); returned
/// lowercase.
///
/// # Errors
/// A sentence saying what is wrong with it.
pub fn parse_b3(text: &str) -> Result<String, &'static str> {
    let hash = text.split_whitespace().next().unwrap_or_default();
    if hash.len() != 64 || !hash.bytes().all(|byte| byte.is_ascii_hexdigit()) {
        return Err("the .b3 file is not a BLAKE3 hash");
    }
    Ok(hash.to_ascii_lowercase())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_hashes_of_nothing_are_the_published_ones() {
        let empty = of(b"");
        assert_eq!(
            empty.sha256,
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        );
        assert_eq!(
            empty.blake3,
            "af1349b9f5f9a1a6a0404dea36dcc9499bcb25c9adc112b7cc9a93cae41f3262"
        );
        assert_eq!(to_hex(&empty.blake2b[..8]), "786a02f742015903");
    }

    #[test]
    fn a_file_hashes_as_its_bytes_do() {
        let folder = tempfile::tempdir().expect("a scratch folder");
        let path = folder.path().join("file");
        let bytes = vec![7u8; CHUNK + 5];
        std::fs::write(&path, &bytes).expect("written");
        assert_eq!(of_file(&path).expect("read"), of(&bytes));
    }

    #[test]
    fn a_b3_file_gives_its_hash_in_lowercase_or_says_what_is_wrong() {
        let hash = "AB".repeat(32);
        assert_eq!(
            parse_b3(&format!("{hash}  renar.exe\n")),
            Ok(hash.to_lowercase())
        );
        assert_eq!(parse_b3(&hash), Ok(hash.to_lowercase()));
        assert!(parse_b3("").is_err());
        assert!(parse_b3("abc  renar.exe").is_err());
        assert!(parse_b3(&"zz".repeat(32)).is_err());
    }
}
