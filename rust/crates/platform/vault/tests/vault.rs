/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:32:08.100327
+ Revised: 	2026/12/28 12:19:21.072213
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

/// Windows takes no more than 2,560 bytes. The largest secrets are far below: a session's token has 189, and the account
/// kept for a start without the server about 1,940, with a name and two addresses as long as the server allows.
#[test]
fn a_secret_has_room_for_2560_bytes_and_a_longer_one_is_refused() {
    let name = format!("test-size-{}", std::process::id());
    let secret = Secret(&name);
    let largest = "x".repeat(2560);
    let saved = secret.save(&largest).and_then(|()| secret.load());
    let refused = secret.save(&"x".repeat(2561));
    let kept = secret.load();
    let removed = secret.forget(); // whatever the outcome
    assert_eq!((saved, removed), (Ok(Some(largest.clone())), Ok(())));
    assert!(refused.is_err());
    assert_eq!(kept, Ok(Some(largest)), "the one before stays");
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
