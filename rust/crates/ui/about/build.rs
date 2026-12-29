/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 03:04:37.110624
+ Revised: 	2026/12/29 01:20:03.330911
*/

//! Hands the list of licenses to the crate. `scripts/app_licenses.py` writes it when the app is packaged; it is not in the
//! repository, because other people's notices carry their email addresses. Without it the list is empty.

use std::path::Path;
use std::{env, fs};

const WRITTEN: &str = "src/licenses.json";
const NONE: &str = r#"{"packages":[],"texts":[]}"#;

fn main() {
    println!("cargo:rerun-if-changed={WRITTEN}");
    let out = env::var("OUT_DIR").expect("cargo sets it");
    let list = fs::read_to_string(WRITTEN).unwrap_or_else(|_| NONE.to_owned());
    fs::write(Path::new(&out).join("licenses.json"), list).expect("a file in the build's folder");
}
