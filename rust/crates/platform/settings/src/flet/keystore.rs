/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:42:16.986716
+ Revised: 	2026/12/25 13:43:03.828582
*/

//! The Flet app's keys in the Android Keystore, reached through `packaging/android/OldSession.kt`.

use jni::objects::{JString, JValue};
use renar_platform_android::{JniError, with_activity};

/// The token in `sealed`, whose key is wrapped in `key`. The error never holds any part of it.
pub fn open(key: &str, sealed: &str) -> Result<String, String> {
    with_activity(|env, activity| {
        let key = env.new_string(key)?;
        let sealed = env.new_string(sealed)?;
        let opened = env
            .call_method(
                activity,
                "oldSessionOpen",
                "(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;",
                &[JValue::Object(&key), JValue::Object(&sealed)],
            )?
            .l()?;
        let text: String = env.get_string(&JString::from(opened))?.into();
        Ok::<_, JniError>(text)
    })
    .map_err(|error| error.to_string())
}

/// Deletes the keys; none there is not an error.
pub fn forget_keys() -> Result<(), String> {
    with_activity(|env, activity| {
        env.call_method(activity, "oldSessionForgetKeys", "()V", &[])?;
        Ok::<_, JniError>(())
    })
    .map_err(|error| error.to_string())
}
