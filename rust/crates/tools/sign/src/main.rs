/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:29:08.485059
+ Revised: 	2026/12/25 13:29:08.485059
*/

//! `renar-sign`: makes and checks the release signatures the in-app updater trusts, in minisign's format.
//!
//! ```text
//! renar-sign keygen <secret-file>          a new secret key (hex), and its public key; never overwrites
//! renar-sign public <secret-file>          the public key, in hex and in minisign's form
//! renar-sign sign <secret-file> <file>...  writes <file>.minisig, signed as this checkout's version
//! renar-sign verify <file>...              checks <file>.minisig against the keys built into the app
//! renar-sign keys                          the built-in keys in minisign's form, the signing key first
//! ```
//!
//! `<secret-file>` may be `-`: the key is then read from standard input, so a decrypted key piped in never rests in
//! a plain file. A file whose name doesn't start with `renar-<version>-` is refused: sign from the release's checkout.

mod secret;
mod signing;

use std::path::Path;
use std::process::ExitCode;

use renar_platform_update::signature::{PublicKey, built_in_keys, to_hex};

use crate::secret::Secret;
use crate::signing::{Problem, Release};

const USAGE: &str = "usage: renar-sign keygen <secret-file> | public <secret-file> | sign <secret-file> <file>... | \
                     verify <file>... | keys";

fn main() -> ExitCode {
    let arguments: Vec<String> = std::env::args().skip(1).collect();
    let words: Vec<&str> = arguments.iter().map(String::as_str).collect();
    match run(&words) {
        Ok(()) => ExitCode::SUCCESS,
        Err(problem) => {
            eprintln!("{problem}");
            ExitCode::FAILURE
        }
    }
}

fn run(words: &[&str]) -> Result<(), Problem> {
    match words {
        ["keygen", path] => {
            print_public(&Secret::create(Path::new(path))?.public());
            Ok(())
        }
        ["public", source] => {
            print_public(&Secret::read(source)?.public());
            Ok(())
        }
        ["sign", source, files @ ..] if !files.is_empty() => {
            sign(&Secret::read(source)?, files, &this_checkout()?)
        }
        ["verify", files @ ..] if !files.is_empty() => verify(files, &this_checkout()?),
        ["keys"] => {
            for key in built_in_keys()? {
                println!("{}", key.to_minisign());
            }
            Ok(())
        }
        _ => Err(Problem::Usage(USAGE)),
    }
}

/// This checkout's version and the keys built into its app.
fn this_checkout() -> Result<Release, Problem> {
    Ok(Release {
        version: env!("CARGO_PKG_VERSION").to_owned(),
        keys: built_in_keys()?,
    })
}

fn print_public(key: &PublicKey) {
    println!("public key (hex): {}", to_hex(key.0.as_bytes()));
    println!("key id (hex):     {}", to_hex(&key.id()));
    println!("minisign form:    {}", key.to_minisign());
}

fn sign(secret: &Secret, files: &[&str], release: &Release) -> Result<(), Problem> {
    for file in files {
        release.sign(secret, Path::new(file))?;
        println!("signed {file}");
    }
    Ok(())
}

/// Checks every file and names each one's result, so one bad file doesn't hide another.
fn verify(files: &[&str], release: &Release) -> Result<(), Problem> {
    let mut failed = 0;
    for file in files {
        match release.verify(Path::new(file)) {
            Ok(()) => println!("{file}: signed by a release key"),
            Err(problem) => {
                println!("{file}: {problem}");
                failed += 1;
            }
        }
    }
    if failed > 0 {
        return Err(Problem::Failed(failed));
    }
    Ok(())
}
