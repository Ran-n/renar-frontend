/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:38:05.532830
+ Revised: 	2026/12/28 04:18:26.004530
*/

//! The folders the system gives the app.

use std::path::PathBuf;

/// Where the app keeps what it must not lose; `None` when the system names none (logged).
#[must_use]
pub fn data_folder() -> Option<PathBuf> {
    system::data()
}

/// Where the app keeps what it can fetch again; the system may empty it.
#[must_use]
pub fn cache_folder() -> Option<PathBuf> {
    system::cache()
}

#[cfg(target_os = "android")]
mod system {
    use std::path::PathBuf;

    use jni::objects::{JObject, JString};
    use renar_platform_android::{JniError, with_activity};

    pub fn data() -> Option<PathBuf> {
        folder("getFilesDir")
    }

    pub fn cache() -> Option<PathBuf> {
        folder("getCacheDir")
    }

    fn folder(getter: &str) -> Option<PathBuf> {
        with_activity(|env, activity| {
            let file = env
                .call_method(activity, getter, "()Ljava/io/File;", &[])?
                .l()?;
            let path: JObject = env
                .call_method(&file, "getPath", "()Ljava/lang/String;", &[])?
                .l()?;
            let path: String = env.get_string(&JString::from(path))?.into();
            Ok::<_, JniError>(PathBuf::from(path))
        })
        .inspect_err(|error| tracing::error!(%error, getter, "the system names no folder"))
        .ok()
    }
}

#[cfg(not(target_os = "android"))]
mod system {
    use std::path::PathBuf;

    use renar_platform_vault::{is_trial, rehearsal};

    /// The folder of the app's own; a copy built for a trial has another.
    fn app() -> &'static str {
        if is_trial() { "Renar trial" } else { "Renar" }
    }

    pub fn data() -> Option<PathBuf> {
        match rehearsal::folder() {
            Some(run) => Some(run.join("data")),
            None => Some(dirs::data_local_dir()?.join(app())),
        }
    }

    pub fn cache() -> Option<PathBuf> {
        match rehearsal::folder() {
            Some(run) => Some(run.join("cache")),
            None => Some(dirs::cache_dir()?.join(app()).join("cache")),
        }
    }
}
