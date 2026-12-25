/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:28.719116
+ Revised: 	2026/12/25 14:19:28.719116
*/

//! How versions compare, and the build number Android knows each one by.

use crate::target::Abi;

/// What a minor or patch number must stay under for a version to have a build number.
const PART_LIMIT: u64 = 100;

/// The numbers of an `x.y.z` version, or `None` when a part isn't a number.
#[must_use]
pub fn parts(version: &str) -> Option<Vec<u64>> {
    version
        .split('.')
        .map(|part| part.trim().parse().ok())
        .collect()
}

/// Whether `candidate` is a higher version than `current`, part by part as numbers (`0.10.0` is over `0.9.9`). A
/// version that can't be read is never newer, nor is anything newer than one.
#[must_use]
pub fn is_newer(candidate: &str, current: &str) -> bool {
    if let (Some(candidate), Some(current)) = (parts(candidate), parts(current)) {
        candidate > current
    } else {
        tracing::warn!(candidate, current, "these app versions can't be compared");
        false
    }
}

/// Android's build number of `version` in the file that holds every CPU's code: major × 10000 + minor × 100 + patch
/// (0.30.0 is 3000). `None` when the version isn't three numbers, or a minor or patch is 100 or more.
#[must_use]
pub fn base_build_number(version: &str) -> Option<u64> {
    let parts = parts(version)?;
    let [major, minor, patch] = parts[..] else {
        return None;
    };
    (minor < PART_LIMIT && patch < PART_LIMIT).then(|| major * 10_000 + minor * 100 + patch)
}

/// Android's build number of `version` in the file for `abi`: the released files for one CPU add 1000, 2000 or 4000
/// to the version's number, and a phone only takes a file whose number is over the installed one.
#[must_use]
pub fn build_number(version: &str, abi: Abi) -> Option<u64> {
    base_build_number(version).map(|base| base + abi.build_offset())
}

/// Whether Android would put `version`'s file for `abi` over a copy whose build number is `installed`. When either
/// number is unknown the answer is yes: Android itself still refuses an older file.
#[must_use]
pub fn installs_over(version: &str, abi: Abi, installed: Option<u64>) -> bool {
    match (build_number(version, abi), installed) {
        (Some(offered), Some(installed)) => offered > installed,
        _ => true,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn versions_compare_as_numbers_not_as_text() {
        assert!(is_newer("0.10.0", "0.9.9"));
        assert!(is_newer("1.0.0", "0.99.99"));
        assert!(is_newer("0.30.1", "0.30.0"));
        assert!(is_newer("0.30.0.1", "0.30.0"));
        assert!(!is_newer("0.30.0", "0.30.0"));
        assert!(!is_newer("0.29.9", "0.30.0"));
    }

    #[test]
    fn a_version_that_cannot_be_read_is_never_newer() {
        for (candidate, current) in [
            ("", "0.1.0"),
            ("1.x.0", "0.1.0"),
            ("2.0.0", "unknown"),
            ("v2.0.0", "1.0.0"),
        ] {
            assert!(!is_newer(candidate, current), "{candidate} over {current}");
        }
    }

    #[test]
    fn a_build_number_comes_from_the_version_and_the_cpu() {
        assert_eq!(base_build_number("0.30.0"), Some(3000));
        assert_eq!(build_number("0.30.0", Abi::Armv7), Some(4000));
        assert_eq!(build_number("0.30.0", Abi::Arm64), Some(5000));
        assert_eq!(build_number("0.30.0", Abi::X86_64), Some(7000));
        assert_eq!(base_build_number("0.25.2"), Some(2502));
        assert_eq!(base_build_number("1.0.0"), Some(10_000));
    }

    #[test]
    fn a_version_without_a_build_number_has_none() {
        for version in ["0.100.0", "0.1.100", "0.30", "0.30.0.1", "unknown"] {
            assert_eq!(base_build_number(version), None, "{version}");
        }
    }

    #[test]
    fn the_next_version_goes_over_the_released_app_on_the_same_cpu() {
        // the last released app, 0.30.0 for arm64-v8a, is build 5000
        assert!(installs_over("0.31.0", Abi::Arm64, Some(5000)));
        assert!(installs_over("0.30.1", Abi::X86_64, Some(7000)));
        assert!(!installs_over("0.30.0", Abi::Arm64, Some(5000)));
    }

    #[test]
    fn a_file_numbered_under_the_installed_copy_does_not_go_over_it() {
        // a copy numbered without its CPU's thousand (3100) can't follow one numbered with it (5000)
        assert!(!installs_over("0.31.0", Abi::Arm64, Some(7100)));
        assert!(installs_over("0.31.0", Abi::Arm64, None));
        assert!(installs_over("0.100.0", Abi::Arm64, Some(5000)));
    }
}
