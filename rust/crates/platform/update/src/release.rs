/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:28.304438
+ Revised: 	2026/12/25 14:19:28.304438
*/

//! A release as it may be offered, and the checks the server's record of one must pass before it is: no state, no
//! network.

use renar_model_api::AppRelease;

/// The largest release the updater downloads: 200 MiB.
pub const MAX_RELEASE_BYTES: u64 = 200 << 20;

/// An update this copy may download: every check that needs no byte of the file has passed.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Offer {
    /// The release's version.
    pub version: String,
    /// The file's name, as the signature states it.
    pub file: String,
    /// Its size, when the feed announces one.
    pub size: Option<u64>,
    /// Its SHA-256, when the feed announces one.
    pub sha256: Option<String>,
    /// Its BLAKE3 hash, lowercase hex, as the signature states it.
    pub blake3: String,
    /// The signature file's text.
    pub signature: String,
    /// Where the file is: an https address, or a path on the reader's own server.
    pub address: String,
    /// What the release says about itself.
    pub notes: Option<String>,
}

/// Why a newer release is not offered.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Refusal {
    /// The server's answer lacks something a download needs.
    Malformed,
    /// Bigger than [`MAX_RELEASE_BYTES`].
    TooLarge,
    /// A whole address that isn't https.
    NotHttps,
}

/// The scheme of `address`, lowercase, or `None` for a path.
#[must_use]
pub fn scheme_of(address: &str) -> Option<String> {
    let (scheme, _) = address.split_once(':')?;
    let mut letters = scheme.chars();
    let starts_right = letters
        .next()
        .is_some_and(|first| first.is_ascii_alphabetic());
    let goes_on_right = letters.all(|c| c.is_ascii_alphanumeric() || matches!(c, '+' | '-' | '.'));
    (starts_right && goes_on_right).then(|| scheme.to_ascii_lowercase())
}

/// Whether `address` is a path on the server's own address: it starts with one `/` (`//host/…` names another host).
#[must_use]
pub fn is_server_path(address: &str) -> bool {
    address.starts_with('/') && !address.starts_with("//")
}

/// Whether a request to `address` may be sent: only an https address, or a path on the reader's server.
#[must_use]
pub fn may_be_fetched(address: &str) -> bool {
    match scheme_of(address) {
        Some(scheme) => scheme == "https",
        None => is_server_path(address),
    }
}

/// Why `release`, which is newer than the running app, must not be downloaded, or `None` when it may be.
#[must_use]
pub fn refusal_of(release: &AppRelease) -> Option<Refusal> {
    let Ok(size) = u64::try_from(release.size_bytes) else {
        return Some(Refusal::Malformed);
    };
    let address = release.download_url.as_str();
    if release.sha256.is_empty() || address.is_empty() {
        return Some(Refusal::Malformed);
    }
    if size > MAX_RELEASE_BYTES {
        return Some(Refusal::TooLarge);
    }
    match scheme_of(address) {
        Some(scheme) if scheme != "https" => Some(Refusal::NotHttps),
        None if !is_server_path(address) => Some(Refusal::Malformed),
        _ => None,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn record(size: i64, address: &str) -> AppRelease {
        AppRelease {
            version: "0.31.0".into(),
            size_bytes: size,
            sha256: "ab".repeat(32),
            download_url: address.into(),
            ..AppRelease::default()
        }
    }

    #[test]
    fn a_record_with_a_size_a_hash_and_a_safe_address_may_be_downloaded() {
        assert_eq!(
            refusal_of(&record(40_000_000, "/app-releases/7/download")),
            None
        );
        assert_eq!(
            refusal_of(&record(40_000_000, "https://files.example/renar.apk")),
            None
        );
        assert_eq!(
            refusal_of(&record(200 << 20, "HTTPS://files.example/renar.apk")),
            None
        );
    }

    #[test]
    fn a_release_over_200_mib_is_too_large() {
        let over = (200 << 20) + 1;
        assert_eq!(
            refusal_of(&record(over, "/app-releases/7/download")),
            Some(Refusal::TooLarge)
        );
    }

    #[test]
    fn a_whole_address_that_is_not_https_is_refused() {
        for address in [
            "http://files.example/renar.apk",
            "ftp://files.example/renar.apk",
            "file:///sdcard/renar.apk",
        ] {
            assert_eq!(
                refusal_of(&record(1, address)),
                Some(Refusal::NotHttps),
                "{address}"
            );
        }
    }

    #[test]
    fn a_record_that_lacks_what_a_download_needs_is_malformed() {
        assert_eq!(
            refusal_of(&record(-1, "/app-releases/7/download")),
            Some(Refusal::Malformed)
        );
        assert_eq!(refusal_of(&record(1, "")), Some(Refusal::Malformed));
        assert_eq!(
            refusal_of(&record(1, "//other.example/renar.apk")),
            Some(Refusal::Malformed)
        );
        assert_eq!(
            refusal_of(&record(1, "renar.apk")),
            Some(Refusal::Malformed)
        );
        let no_hash = AppRelease {
            sha256: String::new(),
            ..record(1, "/app-releases/7/download")
        };
        assert_eq!(refusal_of(&no_hash), Some(Refusal::Malformed));
    }

    #[test]
    fn only_https_and_the_servers_own_paths_are_fetched() {
        assert!(may_be_fetched("https://files.example/renar.apk"));
        assert!(may_be_fetched("/app-releases/7/download"));
        assert!(!may_be_fetched("http://files.example/renar.apk"));
        assert!(!may_be_fetched("//files.example/renar.apk"));
    }
}
