/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:42:18.141756
+ Revised: 	2026/12/28 05:36:13.195255
*/

//! Handing the session over, with a made-up phone in place of the Keystore and the secret store.

use std::cell::{Cell, RefCell};
use std::path::{Path, PathBuf};

use super::{KEYS, Phone, VALUES, forget, hand_over, has_session};

/// As Android writes them: the plugin's base64 ends in a new line, and other secrets lie beside the token.
const SAVED: &str = r#"<?xml version='1.0' encoding='utf-8' standalone='yes' ?>
<map>
    <string name="__androidx_security_crypto_encrypted_prefs_key_keyset__">12a901</string>
    <string name="VGhpcyBpcyB0aGUgcHJlZml4IGZvciBhIHNlY3VyZSBzdG9yYWdlCg_renar.account">YWNjb3VudA==&#10;</string>
    <string name="VGhpcyBpcyB0aGUgcHJlZml4IGZvciBhIHNlY3VyZSBzdG9yYWdlCg_renar.token">c2VhbGVk&#10;</string>
</map>"#;
const SIGNED_OUT: &str = r#"<map>
    <string name="__androidx_security_crypto_encrypted_prefs_key_keyset__">12a901</string>
</map>"#;
const WRAPPED: &str = r#"<map>
    <string name="AESVGhpcyBpcyB0aGUga2V5IGZvciBhIHNlY3VyZSBzdG9yYWdlIEFFUyBLZXkK">d3Jh&#10;cHBlZA==&#10;</string>
</map>"#;

#[derive(Default)]
struct MadeUp {
    session: RefCell<Option<String>>,
    store_refuses: bool,
    store_loses: bool,
    key_gone: bool,
    keys_forgotten: Cell<bool>,
}

impl Phone for MadeUp {
    fn load(&self) -> Result<Option<String>, String> {
        if self.store_refuses {
            return Err("the store refused".to_owned());
        }
        Ok(self.session.borrow().clone())
    }

    fn save(&self, token: &str) -> Result<(), String> {
        if !self.store_loses {
            self.session.replace(Some(token.to_owned()));
        }
        Ok(())
    }

    fn open(&self, key: &str, sealed: &str) -> Result<String, String> {
        if self.key_gone {
            return Err("the key is gone".to_owned());
        }
        assert_eq!(key, "d3Jh\ncHBlZA==\n");
        assert_eq!(sealed, "c2VhbGVk\n");
        Ok("made-up-token".to_owned())
    }

    fn forget_keys(&self) -> Result<(), String> {
        self.keys_forgotten.set(true);
        Ok(())
    }
}

/// The app's own folder in `scratch`, beside the old app's files.
fn old_app(scratch: &Path, values: &str) -> PathBuf {
    let (files, prefs) = (scratch.join("files"), scratch.join("shared_prefs"));
    std::fs::create_dir(&files).expect("made");
    std::fs::create_dir(&prefs).expect("made");
    std::fs::write(prefs.join(VALUES), values).expect("written");
    std::fs::write(prefs.join(KEYS), WRAPPED).expect("written");
    files
}

/// Hands over on `phone`, and says whether the old copy is still whole.
fn old_copy_stays(phone: &MadeUp, values: &str) -> bool {
    let scratch = tempfile::tempdir().expect("a folder");
    let files = old_app(scratch.path(), values);
    let done = hand_over(&files, phone);
    let kept = has_session(&files);
    assert!(done || kept, "what is tried again is still there");
    assert_eq!(
        scratch.path().join("shared_prefs").join(KEYS).exists(),
        kept
    );
    assert_eq!(phone.keys_forgotten.get(), !kept);
    kept
}

#[test]
fn the_session_is_taken_over_and_the_old_copy_goes() {
    let phone = MadeUp::default();
    assert!(!old_copy_stays(&phone, SAVED));
    assert_eq!(phone.session.take().as_deref(), Some("made-up-token"));
}

#[test]
fn a_newer_session_is_never_replaced() {
    let phone = MadeUp {
        session: RefCell::new(Some("newer".to_owned())),
        ..MadeUp::default()
    };
    assert!(!old_copy_stays(&phone, SAVED));
    assert_eq!(phone.session.take().as_deref(), Some("newer"));
}

#[test]
fn a_failure_leaves_no_session_and_keeps_the_old_copy() {
    let failing = [
        MadeUp {
            key_gone: true,
            ..MadeUp::default()
        },
        MadeUp {
            store_loses: true,
            ..MadeUp::default()
        },
        MadeUp {
            store_refuses: true,
            ..MadeUp::default()
        },
    ];
    for phone in failing {
        assert!(old_copy_stays(&phone, SAVED));
        assert_eq!(phone.session.take(), None);
    }
}

#[test]
fn nobody_signed_in_or_a_damaged_file_gives_no_session() {
    for values in [SIGNED_OUT, "<map>\n    <string name=\"VGhp", ""] {
        let phone = MadeUp::default();
        assert!(old_copy_stays(&phone, values));
        assert_eq!(phone.session.take(), None);
    }
}

#[test]
fn a_missing_key_file_gives_no_session() {
    let scratch = tempfile::tempdir().expect("a folder");
    let files = old_app(scratch.path(), SAVED);
    std::fs::remove_file(scratch.path().join("shared_prefs").join(KEYS)).expect("removed");
    let phone = MadeUp::default();
    assert!(!hand_over(&files, &phone), "it is tried again");
    assert!(has_session(&files));
    assert_eq!(phone.session.take(), None);
}

#[test]
fn a_session_given_up_goes_once_the_app_has_its_own_and_is_never_taken() {
    let scratch = tempfile::tempdir().expect("a folder");
    let files = old_app(scratch.path(), SAVED);
    let phone = MadeUp::default();
    assert!(!forget(&files, &phone));
    assert!(has_session(&files), "nobody has signed in yet");
    assert_eq!(phone.session.replace(Some("own".to_owned())), None);
    assert!(forget(&files, &phone));
    assert!(!has_session(&files) && phone.keys_forgotten.get());
    assert_eq!(phone.session.take().as_deref(), Some("own"));
}

#[test]
fn without_the_old_app_the_phone_is_not_asked() {
    let scratch = tempfile::tempdir().expect("a folder");
    let phone = MadeUp::default();
    assert!(hand_over(&scratch.path().join("files"), &phone));
    assert!(!phone.keys_forgotten.get());
    assert_eq!(phone.session.take(), None);
}
