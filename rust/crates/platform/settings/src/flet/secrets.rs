/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:15.409662
+ Revised: 	2026/12/28 05:36:13.360525
*/

//! The Flet app's saved session on Windows: `flutter_secure_storage.dat` beside its settings, one JSON object of
//! texts that Windows encrypted for this user (DPAPI, no extra secret). Only the session's token is taken: the account
//! kept beside it is fetched again, and a confirmation code's address lasts minutes.

use std::io;
use std::path::Path;
use std::ptr::{null, null_mut};

use renar_platform_vault::Secret;
use serde_json::Value;
use windows_sys::Win32::Foundation::LocalFree;
use windows_sys::Win32::Security::Cryptography::{
    CRYPT_INTEGER_BLOB, CRYPTPROTECT_UI_FORBIDDEN, CryptUnprotectData,
};

use crate::store::contents;

const FILE: &str = "flutter_secure_storage.dat";
/// The Flet app's name for the session's token.
const TOKEN: &str = "renar.token";
/// Where this app keeps it (`platform/api/src/token.rs` reads the same name).
const SESSION: Secret = Secret("session");

/// The token of the session saved in `folder`; `None` when there is none. The error never holds the content.
pub fn token(folder: &Path) -> Result<Option<String>, String> {
    let sealed =
        contents(&folder.join(FILE)).map_err(|error| format!("it can't be read: {error}"))?;
    let Some(sealed) = sealed else {
        return Ok(None);
    };
    let plain = opened(&sealed).map_err(|error| format!("Windows couldn't open it: {error}"))?;
    let Ok(Value::Object(secrets)) = serde_json::from_slice(&plain) else {
        return Err("it isn't what the old app used to write".to_owned());
    };
    let token = secrets.get(TOKEN).and_then(Value::as_str);
    Ok(token.filter(|token| !token.is_empty()).map(str::to_owned))
}

/// This app's own session.
pub fn own() -> Result<Option<String>, String> {
    SESSION.load().map_err(|error| error.to_string())
}

/// Keeps `token` as this app's session.
pub fn keep_in_the_vault(token: &str) -> Result<(), String> {
    SESSION.save(token).map_err(|error| error.to_string())
}

/// `sealed` as Windows decrypts it for this user, never asking anything on screen.
fn opened(sealed: &[u8]) -> io::Result<Vec<u8>> {
    let size = u32::try_from(sealed.len()).map_err(|_| io::Error::other("the file is too long"))?;
    let input = CRYPT_INTEGER_BLOB {
        cbData: size,
        pbData: sealed.as_ptr().cast_mut(),
    };
    let mut output = CRYPT_INTEGER_BLOB {
        cbData: 0,
        pbData: null_mut(),
    };
    #[expect(
        unsafe_code,
        reason = "CryptUnprotectData reads `input`, which lives through the call, and allocates `output`"
    )]
    let done = unsafe {
        CryptUnprotectData(
            &raw const input,
            null_mut(),
            null(),
            null(),
            null(),
            CRYPTPROTECT_UI_FORBIDDEN,
            &raw mut output,
        )
    };
    if done == 0 {
        return Err(io::Error::last_os_error());
    }
    Ok(taken(output))
}

/// The bytes Windows allocated in `blob`, copied; its buffer is wiped and freed.
fn taken(blob: CRYPT_INTEGER_BLOB) -> Vec<u8> {
    if blob.pbData.is_null() {
        return Vec::new();
    }
    #[expect(
        unsafe_code,
        reason = "the buffer is the one CryptUnprotectData allocated, of this length, freed exactly once, here"
    )]
    unsafe {
        let bytes = std::slice::from_raw_parts_mut(blob.pbData, blob.cbData as usize);
        let copy = bytes.to_vec();
        bytes.fill(0);
        LocalFree(blob.pbData.cast());
        copy
    }
}

#[cfg(test)]
pub mod tests {
    use std::path::Path;
    use std::ptr::{null, null_mut};

    use windows_sys::Win32::Security::Cryptography::{
        CRYPT_INTEGER_BLOB, CRYPTPROTECT_UI_FORBIDDEN, CryptProtectData,
    };

    use super::{FILE, taken, token};

    /// `text` in `folder`, encrypted the way the Flet app's storage wrote it.
    pub fn write_secrets(folder: &Path, text: &str) {
        let input = CRYPT_INTEGER_BLOB {
            cbData: u32::try_from(text.len()).expect("short"),
            pbData: text.as_ptr().cast_mut(),
        };
        let mut output = CRYPT_INTEGER_BLOB {
            cbData: 0,
            pbData: null_mut(),
        };
        #[expect(
            unsafe_code,
            reason = "CryptProtectData reads `input`, which lives through the call, and allocates `output`"
        )]
        let done = unsafe {
            CryptProtectData(
                &raw const input,
                null(),
                null(),
                null(),
                null(),
                CRYPTPROTECT_UI_FORBIDDEN,
                &raw mut output,
            )
        };
        assert_ne!(done, 0, "Windows encrypts for this user");
        std::fs::write(folder.join(FILE), taken(output)).expect("written");
    }

    /// What the old app keeps while somebody is signed in with `session`.
    pub fn signed_in(session: &str) -> String {
        serde_json::json!({ "renar.token": session, "renar.account": "{}" }).to_string()
    }

    #[test]
    fn the_saved_session_s_token_is_read() {
        let folder = tempfile::tempdir().expect("a folder");
        write_secrets(folder.path(), &signed_in("made-up-token"));
        assert_eq!(token(folder.path()), Ok(Some("made-up-token".to_owned())));
    }

    #[test]
    fn a_file_an_antivirus_holds_for_a_moment_is_read_after_it() {
        use std::os::windows::fs::OpenOptionsExt;

        let folder = tempfile::tempdir().expect("a folder");
        write_secrets(folder.path(), &signed_in("made-up-token"));
        let mut alone = std::fs::File::options();
        let held = alone
            .read(true)
            .share_mode(0)
            .open(folder.path().join(FILE));
        let held = held.expect("nobody else has it");
        std::thread::spawn(move || {
            std::thread::sleep(std::time::Duration::from_millis(60));
            drop(held);
        });
        assert_eq!(token(folder.path()), Ok(Some("made-up-token".to_owned())));
    }

    #[test]
    fn no_file_or_one_without_a_session_gives_none_and_a_damaged_one_an_error() {
        let folder = tempfile::tempdir().expect("a folder");
        assert_eq!(token(folder.path()), Ok(None));
        std::fs::write(folder.path().join(FILE), b"not what Windows wrote").expect("written");
        assert!(token(folder.path()).is_err());
        write_secrets(
            folder.path(),
            r#"{"renar.confirm_code_email": "reader@example.com"}"#,
        );
        assert_eq!(token(folder.path()), Ok(None));
    }
}
