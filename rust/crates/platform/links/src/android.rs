/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 06:31:23.329009
+ Revised: 	2026/12/27 06:31:23.329009
*/

//! Android, through the activity's `takeOpenedLink` (packaging/android/MainActivity.kt).

use jni::objects::JString;
use renar_platform_android::with_activity;

/// The address kept by `LinkActivity`, which is forgotten with this.
pub fn take_opened() -> Option<String> {
    let taken = with_activity(|env, activity| {
        let link = env
            .call_method(activity, "takeOpenedLink", "()Ljava/lang/String;", &[])?
            .l()?;
        if link.is_null() {
            return Ok(None);
        }
        let link: String = env.get_string(&JString::from(link))?.into();
        Ok(Some(link))
    });
    taken.unwrap_or_else(|error| {
        tracing::warn!(error = %error.0, "couldn't ask which link the app was opened with");
        None
    })
}
