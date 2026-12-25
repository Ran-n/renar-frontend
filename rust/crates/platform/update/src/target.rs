/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:28.589135
+ Revised: 	2026/12/25 14:19:28.589135
*/

//! Which copy of Renar this is: its version, where it was built, how it reached the device, and the name of the
//! release file it updates itself from.

/// The version this copy runs.
pub const VERSION: &str = env!("CARGO_PKG_VERSION");

/// How a copy that was never built for release names its channel.
pub const SOURCE: &str = "source";

/// The channel of a copy installed from a downloaded Android file: the only one on a phone that updates itself.
pub const APK: &str = "apk";

/// The one computer a release is built for, as its files name it.
pub const WINDOWS: &str = "windows-x86_64";

/// How this copy reached the device (`apk`, `aab`, …), as the build stamped it in `RENAR_BUILD_CHANNEL`; a copy
/// nobody stamped is [`SOURCE`].
#[must_use]
pub fn channel() -> &'static str {
    option_env!("RENAR_BUILD_CHANNEL").unwrap_or(SOURCE)
}

/// The commit this copy was built from, as the build stamped it in `RENAR_BUILD_ID`.
#[must_use]
pub fn build_id() -> &'static str {
    option_env!("RENAR_BUILD_ID").unwrap_or("unknown")
}

/// The computer this copy was released for, as the build stamped it in `RENAR_RELEASE_TARGET`.
#[must_use]
pub fn release_target() -> Option<&'static str> {
    option_env!("RENAR_RELEASE_TARGET")
}

/// An Android CPU with a release file of its own.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Abi {
    /// 32-bit ARM.
    Armv7,
    /// 64-bit ARM: nearly every phone.
    Arm64,
    /// x86-64: emulators and a few tablets.
    X86_64,
}

impl Abi {
    /// Every one, in the order of their build numbers.
    pub const ALL: [Self; 3] = [Self::Armv7, Self::Arm64, Self::X86_64];

    /// The one this copy was compiled for.
    #[must_use]
    pub const fn of_this_copy() -> Option<Self> {
        if cfg!(target_arch = "aarch64") {
            Some(Self::Arm64)
        } else if cfg!(target_arch = "arm") {
            Some(Self::Armv7)
        } else if cfg!(target_arch = "x86_64") {
            Some(Self::X86_64)
        } else {
            None
        }
    }

    /// The one a device whose kernel names its CPU `machine` takes. `armv8l` is a 32-bit system on a 64-bit CPU.
    #[must_use]
    pub fn for_machine(machine: &str) -> Option<Self> {
        match machine.to_lowercase().as_str() {
            "aarch64" => Some(Self::Arm64),
            "armv7l" | "armv8l" => Some(Self::Armv7),
            "x86_64" => Some(Self::X86_64),
            _ => None,
        }
    }

    /// Android's name for it.
    #[must_use]
    pub const fn name(self) -> &'static str {
        match self {
            Self::Armv7 => "armeabi-v7a",
            Self::Arm64 => "arm64-v8a",
            Self::X86_64 => "x86_64",
        }
    }

    /// What its release file adds to the version's build number.
    #[must_use]
    pub const fn build_offset(self) -> u64 {
        match self {
            Self::Armv7 => 1000,
            Self::Arm64 => 2000,
            Self::X86_64 => 4000,
        }
    }

    /// What the server calls the releases for it.
    #[must_use]
    pub fn platform(self) -> String {
        format!("android-{}", self.name())
    }
}

/// Which updater a copy runs.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Kind {
    /// A phone's downloaded copy: it asks the server and hands the file to Android.
    Android(Abi),
    /// A released Windows copy: it asks the forges and runs the setup.
    Windows,
    /// Every other copy (from a store, from source, another system): something else updates it, or nothing does.
    None,
}

/// What decides a copy's updater.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Build<'a> {
    /// Whether it runs on Android.
    pub android: bool,
    /// Its channel ([`channel`]).
    pub channel: &'a str,
    /// The computer it was released for ([`release_target`]).
    pub target: Option<&'a str>,
    /// The CPU it was compiled for.
    pub abi: Option<Abi>,
}

impl Build<'static> {
    /// This copy.
    #[must_use]
    pub fn this() -> Self {
        Self {
            android: cfg!(target_os = "android"),
            channel: channel(),
            target: release_target(),
            abi: Abi::of_this_copy(),
        }
    }
}

/// The updater `copy` runs. A phone's copy from Google Play never updates itself: the store forbids it. An Android
/// copy for a CPU without a release file has none either.
#[must_use]
pub fn update_kind(copy: Build) -> Kind {
    if copy.android {
        return match (copy.channel, copy.abi) {
            (APK, Some(abi)) => Kind::Android(abi),
            (APK, None) => {
                tracing::warn!("no release file for this CPU: the app doesn't update itself");
                Kind::None
            }
            _ => Kind::None,
        };
    }
    match copy.target {
        Some(WINDOWS) if cfg!(windows) => Kind::Windows,
        Some(other) if other != WINDOWS => {
            tracing::warn!(
                target = other,
                "not a release target: the app doesn't update itself"
            );
            Kind::None
        }
        _ => Kind::None,
    }
}

/// The Android file of `version` for `abi`.
#[must_use]
pub fn apk_name(version: &str, abi: Abi) -> String {
    format!("renar-{version}-{}.apk", abi.name())
}

/// The Windows setup of `version`.
#[must_use]
pub fn setup_name(version: &str) -> String {
    format!("renar-{version}-{WINDOWS}-setup.exe")
}

/// The version in the name of a Windows setup, or `None` for a file named otherwise.
#[must_use]
pub fn setup_version(file: &str) -> Option<&str> {
    let named = file.strip_prefix("renar-")?.strip_suffix("-setup.exe")?;
    named.strip_suffix(WINDOWS)?.strip_suffix('-')
}

#[cfg(test)]
mod tests;
