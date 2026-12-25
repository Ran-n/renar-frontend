/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:15.409662
+ Revised: 	2026/12/25 13:52:15.409662
*/

//! The Flet app's saved session on Windows: `flutter_secure_storage.dat` beside its settings, one JSON object of
//! texts that Windows encrypted for this user (DPAPI, no extra secret). Only the session's token is taken: the account
//! kept beside it is fetched again, and a confirmation code's address lasts minutes.

use std::fs;
use std::io::{self, ErrorKind};
use std::path::Path;
use std::ptr::{null, null_mut};

use renar_platform_vault::Secret;
use serde_json::Value;
use windows_sys::Win32::Foundation::LocalFree;
use windows_sys::Win32::Security::Cryptography::{
    CRYPT_INTEGER_BLOB, CRYPTPROTECT_UI_FORBIDDEN, CryptUnprotectData,
};

const FILE: &str = "flutter_secure_storage.dat";
/// The Flet app's name for the session's token.
const TOKEN: &str = "renar.token";
/// Where this app keeps it (`platform/api/src/token.rs` reads the same name).
const SESSION: Secret = Secret("session");

/// The token of the session saved in `folder`; `None` when there is none or it can't be read (logged, never the
/// content).
pub fn token(folder: &Path) -> Option<String> {
    let sealed = match fs::read(folder.join(FILE)) {
        Ok(sealed) => sealed,
        Err(error) if error.kind() == ErrorKind::NotFound => return None,
        Err(error) => {
            tracing::error!(%error, "the old app's session can't be read");
            return None;
        }
    };
    let plain = opened(&sealed)
        .inspect_err(|error| tracing::error!(%error, "Windows couldn't open the old app's session"))
        .ok()?;
    let Ok(Value::Object(secrets)) = serde_json::from_slice(&plain) else {
        tracing::error!("the old app's session isn't what it used to write");
        return None;
    };
    let token = secrets.get(TOKEN)?.as_str()?;
    (!token.is_empty()).then(|| token.to_owned())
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
        assert_eq!(token(folder.path()), Some("made-up-token".to_owned()));
    }

    #[test]
    fn no_file_a_damaged_one_or_one_without_a_session_gives_none() {
        let folder = tempfile::tempdir().expect("a folder");
        assert_eq!(token(folder.path()), None);
        std::fs::write(folder.path().join(FILE), b"not what Windows wrote").expect("written");
        assert_eq!(token(folder.path()), None);
        write_secrets(
            folder.path(),
            r#"{"renar.confirm_code_email": "reader@example.com"}"#,
        );
        assert_eq!(token(folder.path()), None);
    }
}
