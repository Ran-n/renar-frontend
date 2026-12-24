/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:32:07.929429
+ Revised: 	2026/12/24 23:00:21.482755
*/

//! The Android secret store: the Kotlin side (`packaging/android/SecretVault.kt`) encrypts with an AES/GCM key in the
//! Android Keystore and keeps the ciphertext in the app's no-backup folder. Every failure comes back as an error.

use jni::objects::{JString, JValue};
use renar_platform_android::{JniError, with_activity};

use crate::VaultError;

/// The stored secret, or `None` when there is none.
pub fn load(name: &str) -> Result<Option<String>, VaultError> {
    with_activity(|env, activity| {
        let name = env.new_string(name)?;
        let value = env
            .call_method(
                activity,
                "secretLoad",
                "(Ljava/lang/String;)Ljava/lang/String;",
                &[JValue::Object(&name)],
            )?
            .l()?;
        if value.is_null() {
            return Ok(None);
        }
        let text: String = env.get_string(&JString::from(value))?.into();
        Ok::<_, JniError>(Some(text))
    })
    .map_err(|error| VaultError::Store(error.to_string()))
}

/// Stores `value` as the secret `name`, replacing any stored one.
pub fn save(name: &str, value: &str) -> Result<(), VaultError> {
    with_activity(|env, activity| {
        let name = env.new_string(name)?;
        let value = env.new_string(value)?;
        env.call_method(
            activity,
            "secretSave",
            "(Ljava/lang/String;Ljava/lang/String;)V",
            &[JValue::Object(&name), JValue::Object(&value)],
        )?;
        Ok::<_, JniError>(())
    })
    .map_err(|error| VaultError::Store(error.to_string()))
}

/// Removes the secret `name`; none stored is not an error.
pub fn forget(name: &str) -> Result<(), VaultError> {
    with_activity(|env, activity| {
        let name = env.new_string(name)?;
        env.call_method(
            activity,
            "secretForget",
            "(Ljava/lang/String;)V",
            &[JValue::Object(&name)],
        )?;
        Ok::<_, JniError>(())
    })
    .map_err(|error| VaultError::Store(error.to_string()))
}
