/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:12.932141
+ Revised: 	2026/12/25 01:41:26.178754
*/

//! Copies the certificate `RENAR_EXTRA_CA` names into the build, so a timing build trusts the bench server
//! (`rust/bench`). Without it the build trusts the public authorities only. Refuses a release build that would talk
//! plain http.

use std::{env, fs, path::PathBuf};

fn main() {
    println!("cargo:rerun-if-env-changed=RENAR_EXTRA_CA");
    println!("cargo:rerun-if-env-changed=RENAR_API_URL");
    let plain = env::var("RENAR_API_URL").is_ok_and(|url| !url.starts_with("https://"));
    let release = env::var("PROFILE").is_ok_and(|profile| profile == "release");
    assert!(
        !(plain && release),
        "a release build talks https only: RENAR_API_URL isn't"
    );
    let pem = env::var_os("RENAR_EXTRA_CA").map_or_else(Vec::new, |path| {
        println!("cargo:rerun-if-changed={}", path.display());
        fs::read(&path).expect("RENAR_EXTRA_CA names a readable file")
    });
    let out = PathBuf::from(env::var_os("OUT_DIR").expect("cargo sets OUT_DIR"));
    fs::write(out.join("extra_ca.pem"), pem).expect("OUT_DIR is writable");
}
