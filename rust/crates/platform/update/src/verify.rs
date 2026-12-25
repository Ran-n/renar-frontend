/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:28.673000
+ Revised: 	2026/12/25 14:19:28.673000
*/

//! Whether a file on disk is the signed release: its size, its hashes, then the release signature over its bytes.
//! Nothing is installed before this says so.

use std::path::Path;

use crate::release::Offer;
use crate::signature::PublicKey;
use crate::signature::hashes::of_file;
use crate::signature::minisign::{Statement, check_statement};

/// What a downloaded file is, as far as the release can tell.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Verdict {
    /// The size, the hashes and the release signature all hold.
    Intact,
    /// The size or a hash differs from the release's.
    Damaged,
    /// The bytes match the release's hashes, but no release key signed them.
    Unsigned,
}

/// The verdict on the file at `path`, with the reason when it isn't intact. The size is checked first, then the
/// SHA-256 the feed announced and the BLAKE3 the signature states, then the signature over the BLAKE2b-512 hash.
/// It reads the whole file: call it off the screen's thread.
///
/// # Errors
/// The file couldn't be read.
pub fn file_verdict(
    offer: &Offer,
    path: &Path,
    keys: &[PublicKey],
) -> std::io::Result<(Verdict, Option<String>)> {
    let size = std::fs::metadata(path)?.len();
    if let Some(expected) = offer.size.filter(|expected| *expected != size) {
        return Ok((
            Verdict::Damaged,
            Some(format!("{size} of {expected} bytes")),
        ));
    }
    let digests = of_file(path)?;
    if let Some(expected) = offer
        .sha256
        .as_deref()
        .filter(|expected| !expected.eq_ignore_ascii_case(&digests.sha256))
    {
        let found = &digests.sha256;
        return Ok((
            Verdict::Damaged,
            Some(format!("sha256 {found} (expected {expected})")),
        ));
    }
    if !offer.blake3.eq_ignore_ascii_case(&digests.blake3) {
        let (found, expected) = (&digests.blake3, &offer.blake3);
        return Ok((
            Verdict::Damaged,
            Some(format!("blake3 {found} (expected {expected})")),
        ));
    }
    let statement = Statement {
        version: offer.version.clone(),
        file: offer.file.clone(),
        blake3: offer.blake3.clone(),
    };
    let signed = check_statement(&offer.signature, &statement, keys)
        .and_then(|(signature, key)| signature.check_file(&key, &digests.blake2b));
    Ok(match signed {
        Ok(()) => (Verdict::Intact, None),
        Err(problem) => (Verdict::Unsigned, Some(problem.to_string())),
    })
}

#[cfg(test)]
pub(crate) mod tests {
    use std::path::PathBuf;

    use tempfile::TempDir;

    use super::*;
    use crate::signature::hashes;
    use crate::signature::minisign::testing::{key_pair, sign};

    pub(crate) const FILE: &[u8] = b"the bytes of the new version";

    /// An offer of `bytes` as version 0.31.0, signed with the test key, which is returned beside it.
    pub(crate) fn offer_of(bytes: &[u8]) -> (Offer, PublicKey) {
        let (secret, public) = key_pair(5);
        let digests = hashes::of(bytes);
        let file = "renar-0.31.0-arm64-v8a.apk".to_owned();
        let statement = Statement {
            version: "0.31.0".into(),
            file: file.clone(),
            blake3: digests.blake3.clone(),
        };
        let offer = Offer {
            version: "0.31.0".into(),
            file,
            size: Some(bytes.len() as u64),
            sha256: Some(digests.sha256),
            blake3: digests.blake3,
            signature: sign(&secret, &digests.blake2b, &statement),
            address: "/app-releases/7/download".into(),
            notes: None,
        };
        (offer, public)
    }

    fn on_disk(bytes: &[u8]) -> (TempDir, PathBuf) {
        let folder = tempfile::tempdir().expect("a scratch folder");
        let path = folder.path().join("download.part");
        std::fs::write(&path, bytes).expect("written");
        (folder, path)
    }

    fn verdict(offer: &Offer, bytes: &[u8], key: PublicKey) -> Verdict {
        let (_folder, path) = on_disk(bytes);
        file_verdict(offer, &path, &[key]).expect("read").0
    }

    #[test]
    fn the_signed_file_is_intact() {
        let (offer, key) = offer_of(FILE);
        assert_eq!(verdict(&offer, FILE, key), Verdict::Intact);
    }

    #[test]
    fn a_file_of_another_size_or_with_a_changed_byte_is_damaged() {
        let (offer, key) = offer_of(FILE);
        assert_eq!(
            verdict(&offer, &FILE[..FILE.len() - 1], key),
            Verdict::Damaged
        );
        let mut changed = FILE.to_vec();
        changed[3] ^= 1;
        assert_eq!(verdict(&offer, &changed, key), Verdict::Damaged);
    }

    #[test]
    fn a_wrong_announced_hash_is_damage_even_when_the_other_holds() {
        let (offer, key) = offer_of(FILE);
        let wrong_sha = Offer {
            sha256: Some(hashes::of(b"other").sha256),
            ..offer.clone()
        };
        assert_eq!(verdict(&wrong_sha, FILE, key), Verdict::Damaged);
        let wrong_blake3 = Offer {
            blake3: hashes::of(b"other").blake3,
            ..offer
        };
        assert_eq!(verdict(&wrong_blake3, FILE, key), Verdict::Damaged);
    }

    #[test]
    fn the_hashes_may_be_written_in_capitals() {
        let (offer, key) = offer_of(FILE);
        let capitals = Offer {
            sha256: offer.sha256.as_deref().map(str::to_uppercase),
            ..offer
        };
        assert_eq!(verdict(&capitals, FILE, key), Verdict::Intact);
    }

    #[test]
    fn matching_bytes_nobody_trusted_signed_are_unsigned() {
        let (offer, _) = offer_of(FILE);
        let (_, stranger) = key_pair(9);
        assert_eq!(verdict(&offer, FILE, stranger), Verdict::Unsigned);
    }

    #[test]
    fn a_server_that_serves_other_bytes_under_matching_hashes_is_caught_by_the_signature() {
        // the server announces the hashes of its own file, but the signature is the real release's
        let (genuine, key) = offer_of(FILE);
        let (forged, _) = offer_of(b"a file the server made up");
        let offer = Offer {
            signature: genuine.signature,
            ..forged
        };
        assert_eq!(
            verdict(&offer, b"a file the server made up", key),
            Verdict::Unsigned
        );
    }

    #[test]
    fn a_forge_file_without_an_announced_size_is_checked_by_its_blake3_and_signature() {
        let (offer, key) = offer_of(FILE);
        let forge = Offer {
            size: None,
            sha256: None,
            ..offer
        };
        assert_eq!(verdict(&forge, FILE, key), Verdict::Intact);
        assert_eq!(verdict(&forge, b"other bytes", key), Verdict::Damaged);
    }
}
