/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:55:24.704829
+ Revised: 	2026/12/28 16:33:08.506205
*/

//! Android, through the activity's `pickFile`, `saveFile`, `share` and `copiedText` (packaging/android/MainActivity.kt).

use std::fs;
use std::path::Path;

use jni::objects::{JObject, JString, JValue};
use renar_platform_android::{JniError, request, with_activity};

use crate::disk::{aside, read};
use crate::{File, FileError, Saved, Shared};

fn refused(error: &JniError) -> FileError {
    FileError::System(error.0.clone())
}

pub async fn pick(kinds: &[&str], limit: usize) -> Result<Option<File>, FileError> {
    let kinds = kinds.join(",");
    let most = i32::try_from(limit).unwrap_or(i32::MAX);
    let answer = request(move |env, activity, id| {
        let kinds = env.new_string(kinds)?;
        env.call_method(
            activity,
            "pickFile",
            "(JLjava/lang/String;I)V",
            &[JValue::Long(id), JValue::Object(&kinds), JValue::Int(most)],
        )?;
        Ok(())
    })
    .await
    .map_err(|error| refused(&error))?;
    // a copy in the cache folder, and the file's own name, which can hold anything
    let Some((copy, name)) = answer.as_deref().and_then(|text| text.split_once('\n')) else {
        return Ok(None);
    };
    let (copy, name) = (copy.to_owned(), name.to_owned());
    aside(move || {
        let file = read(Path::new(&copy), name, limit);
        if let Err(error) = fs::remove_file(&copy) {
            tracing::warn!(%error, "a picked file's copy couldn't be deleted");
        }
        file.map(Some)
    })
    .await
}

pub async fn save(file: &Path, name: &str, kind: &str) -> Result<Saved, FileError> {
    let answer = request(|env, activity, id| {
        let path = env.new_string(file.to_string_lossy())?;
        let name = env.new_string(name)?;
        let kind = env.new_string(kind)?;
        env.call_method(
            activity,
            "saveFile",
            "(JLjava/lang/String;Ljava/lang/String;Ljava/lang/String;)V",
            &[
                JValue::Long(id),
                JValue::Object(&path),
                JValue::Object(&name),
                JValue::Object(&kind),
            ],
        )?;
        Ok(())
    })
    .await
    .map_err(|error| refused(&error))?;
    // the document's address when it was saved
    Ok(answer.map_or(Saved::Cancelled, |_| Saved::Done))
}

#[expect(
    clippy::unused_async,
    reason = "the same call as Windows's, which waits"
)]
pub async fn copied_text() -> Result<Option<String>, FileError> {
    with_activity(|env, activity| {
        let text = env
            .call_method(activity, "copiedText", "()Ljava/lang/String;", &[])?
            .l()?;
        if text.is_null() {
            return Ok(None);
        }
        let text: String = env.get_string(&JString::from(text))?.into();
        Ok(Some(text))
    })
    .map_err(|error| refused(&error))
}

pub fn share(shared: &Shared, kind: &str) -> Result<(), FileError> {
    with_activity(|env, activity| {
        let kind = env.new_string(kind)?;
        let (mut name, mut bytes) = (JObject::null(), JObject::null());
        if let Some(file) = &shared.file {
            name = env.new_string(&file.name)?.into();
            bytes = env.byte_array_from_slice(&file.bytes)?.into();
        }
        let text = match &shared.text {
            Some(text) => env.new_string(text)?.into(),
            None => JObject::null(),
        };
        env.call_method(
            activity,
            "share",
            "(Ljava/lang/String;Ljava/lang/String;[BLjava/lang/String;)V",
            &[
                JValue::Object(&name),
                JValue::Object(&kind),
                JValue::Object(&bytes),
                JValue::Object(&text),
            ],
        )?;
        Ok(())
    })
    .map_err(|error| refused(&error))
}
