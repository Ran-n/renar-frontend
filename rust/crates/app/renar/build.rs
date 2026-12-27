/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 00:16:00.618027
+ Revised: 	2026/12/28 00:16:00.618027
*/

//! The program's own link options.

/// What Linux and macOS give a program's first thread; Windows gives it 1 MB, and the window, the page and the work of a
/// screen all run on it.
const STACK: u32 = 8 * 1024 * 1024;

fn main() {
    println!("cargo::rerun-if-changed=build.rs");
    if std::env::var("CARGO_CFG_TARGET_ENV").is_ok_and(|env| env == "msvc") {
        println!("cargo::rustc-link-arg-bins=/STACK:{STACK}");
    }
}
