/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:55:24.993384
+ Revised: 	2026/12/24 23:00:21.179430
*/

//! Android, through the activity's `scanBarcode` (packaging/android/MainActivity.kt).

use jni::objects::JValue;
use renar_platform_android::request;

use crate::{Look, ScanError};

/// The camera screen's answer as it gave it; `None` when it was closed.
pub async fn scan(look: &Look) -> Result<Option<String>, ScanError> {
    let look = serde_json::to_string(look).map_err(|error| ScanError(error.to_string()))?;
    request(move |env, activity, id| {
        let look = env.new_string(look)?;
        env.call_method(
            activity,
            "scanBarcode",
            "(JLjava/lang/String;)V",
            &[JValue::Long(id), JValue::Object(&look)],
        )?;
        Ok(())
    })
    .await
    .map(|answer| answer.text)
    .map_err(|error| ScanError(error.0))
}
