/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:28.630602
+ Revised: 	2026/12/25 14:19:28.630602
*/

//! Which copies update themselves, and from which file.

use super::*;

fn phone(channel: &str, abi: Option<Abi>) -> Build<'_> {
    Build {
        android: true,
        channel,
        target: None,
        abi,
    }
}

#[test]
fn only_a_downloaded_android_copy_updates_itself_on_a_phone() {
    assert_eq!(
        update_kind(phone("apk", Some(Abi::Arm64))),
        Kind::Android(Abi::Arm64)
    );
    for channel in ["aab", "source", "web", "unknown", ""] {
        assert_eq!(
            update_kind(phone(channel, Some(Abi::Arm64))),
            Kind::None,
            "{channel}"
        );
    }
    assert_eq!(update_kind(phone("apk", None)), Kind::None);
}

#[test]
fn a_computer_copy_from_source_never_updates_itself() {
    let copy = Build {
        android: false,
        channel: SOURCE,
        target: None,
        abi: Some(Abi::X86_64),
    };
    assert_eq!(update_kind(copy), Kind::None);
    let odd = Build {
        target: Some("amiga-68k"),
        ..copy
    };
    assert_eq!(update_kind(odd), Kind::None);
}

#[test]
fn each_device_takes_the_file_named_for_its_cpu() {
    assert_eq!(apk_name("0.31.0", Abi::Arm64), "renar-0.31.0-arm64-v8a.apk");
    assert_eq!(
        apk_name("0.31.0", Abi::Armv7),
        "renar-0.31.0-armeabi-v7a.apk"
    );
    assert_eq!(apk_name("0.31.0", Abi::X86_64), "renar-0.31.0-x86_64.apk");
    assert_eq!(Abi::Arm64.platform(), "android-arm64-v8a");
    assert_eq!(
        setup_name("0.31.0"),
        "renar-0.31.0-windows-x86_64-setup.exe"
    );
}

#[test]
fn a_setups_name_gives_its_version_back() {
    assert_eq!(setup_version(&setup_name("0.31.0")), Some("0.31.0"));
    for other in [
        "renar-0.31.0-windows-x64-setup.exe",
        "renar-0.31.0-windows-x86_64-portable.zip",
        "setup.exe",
    ] {
        assert_eq!(setup_version(other), None, "{other}");
    }
}

#[test]
fn a_kernel_name_picks_the_cpu_as_the_released_app_did() {
    assert_eq!(Abi::for_machine("aarch64"), Some(Abi::Arm64));
    assert_eq!(Abi::for_machine("armv8l"), Some(Abi::Armv7));
    assert_eq!(Abi::for_machine("ARMv7l"), Some(Abi::Armv7));
    assert_eq!(Abi::for_machine("x86_64"), Some(Abi::X86_64));
    assert_eq!(Abi::for_machine("riscv64"), None);
}
