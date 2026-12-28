/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:32:08.100327
+ Revised: 	2026/12/28 05:36:13.651036
*/

//! Windows Credential Manager, against a name only this test uses and removes at the end.
#![cfg(windows)]

use std::time::{SystemTime, UNIX_EPOCH};

use renar_platform_vault::{Secret, VaultError};

#[test]
fn a_secret_is_saved_replaced_read_and_forgotten() {
    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_or(0, |d| d.as_nanos());
    let name = format!("test-{}-{now}", std::process::id());
    let secret = Secret(&name);
    let outcome = round_trip(secret);
    let removed = secret.forget(); // whatever the outcome
    assert_eq!(outcome, Ok(()));
    assert_eq!(removed, Ok(()), "forgetting nothing is not an error");
}

fn round_trip(secret: Secret) -> Result<(), VaultError> {
    assert_eq!(secret.load()?, None, "a fresh name holds nothing");
    secret.save("first")?;
    assert_eq!(secret.load()?.as_deref(), Some("first"));
    secret.save("sec\u{f3}nd")?;
    assert_eq!(
        secret.load()?.as_deref(),
        Some("sec\u{f3}nd"),
        "saving again replaces it"
    );
    secret.save("")?;
    assert_eq!(secret.load()?, None, "an emptied one is none");
    secret.erase()?;
    assert_eq!(secret.load()?, None);
    Ok(())
}
