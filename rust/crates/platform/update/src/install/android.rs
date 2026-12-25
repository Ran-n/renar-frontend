/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:27.633275
+ Revised: 	2026/12/25 14:19:27.633275
*/

//! Android: the verified file goes to the system's package installer through `MainActivity.installApk`
//! (packaging/android/UpdateInstaller.kt). Android then asks the reader, and refuses a file signed with another key
//! or numbered under the installed copy.

use std::path::{Path, PathBuf};

use jni::objects::{JString, JValue};
use renar_platform_android::{JniError, with_activity};

use super::{Handed, handed_of};

/// The app's cache folder.
///
/// # Errors
/// [`JniError`] when the activity can't be reached.
pub fn cache_folder() -> Result<PathBuf, JniError> {
    with_activity(|env, activity| {
        let folder = env
            .call_method(activity, "getCacheDir", "()Ljava/io/File;", &[])?
            .l()?;
        let path = env
            .call_method(&folder, "getAbsolutePath", "()Ljava/lang/String;", &[])?
            .l()?;
        let path: String = env.get_string(&JString::from(path))?.into();
        Ok(PathBuf::from(path))
    })
}

/// The build number Android knows the installed copy by, or `None` when it can't be read.
#[must_use]
pub fn installed_build() -> Option<u64> {
    let number = with_activity(|env, activity| {
        Ok(env
            .call_method(activity, "installedBuild", "()J", &[])?
            .j()?)
    });
    match number {
        Ok(number) => u64::try_from(number).ok().filter(|number| *number > 0),
        Err(error) => {
            tracing::warn!(%error, "the installed build number couldn't be read");
            None
        }
    }
}

/// Hands the file at `apk` to the package installer. It copies the whole file: call it off the screen's thread.
#[must_use]
pub fn install(apk: &Path) -> Handed {
    let answer = with_activity(|env, activity| {
        let path = env.new_string(apk.display().to_string())?;
        let call = env.call_method(
            activity,
            "installApk",
            "(Ljava/lang/String;)Ljava/lang/String;",
            &[JValue::Object(&path)],
        );
        let answer = call?.l()?;
        if answer.is_null() {
            return Ok(String::new());
        }
        let answer: String = env.get_string(&JString::from(answer))?.into();
        Ok(answer)
    });
    match answer {
        Ok(answer) => handed_of(&answer),
        Err(error) => handed_of(&format!("error:{error}")),
    }
}
