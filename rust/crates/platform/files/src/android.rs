/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:55:24.704829
+ Revised: 	2026/12/25 14:19:34.448217
*/

//! Android, through the activity's `pickFile`, `saveFile`, `shareFile` and `copiedText` (packaging/android/MainActivity.kt).

use std::path::Path;

use jni::objects::{JString, JValue};
use renar_platform_android::{Answer, JniError, request, with_activity};

use crate::{File, FileError, Saved};

fn refused(error: &JniError) -> FileError {
    FileError::System(error.0.clone())
}

pub async fn pick(kinds: &[&str], limit: usize) -> Result<Option<File>, FileError> {
    let kinds = kinds.join(",");
    let limit = i32::try_from(limit).unwrap_or(i32::MAX);
    let answer = request(move |env, activity, id| {
        let kinds = env.new_string(kinds)?;
        env.call_method(
            activity,
            "pickFile",
            "(JLjava/lang/String;I)V",
            &[JValue::Long(id), JValue::Object(&kinds), JValue::Int(limit)],
        )?;
        Ok(())
    })
    .await
    .map_err(|error| refused(&error))?;
    Ok(match answer {
        Answer {
            text: Some(name),
            bytes: Some(bytes),
        } => Some(File { name, bytes }),
        _ => None,
    })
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
    Ok(answer.text.map_or(Saved::Cancelled, |_| Saved::Done))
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

pub fn share(file: &File, kind: &str) -> Result<(), FileError> {
    with_activity(|env, activity| {
        let name = env.new_string(&file.name)?;
        let kind = env.new_string(kind)?;
        let bytes = env.byte_array_from_slice(&file.bytes)?;
        env.call_method(
            activity,
            "shareFile",
            "(Ljava/lang/String;Ljava/lang/String;[B)V",
            &[
                JValue::Object(&name),
                JValue::Object(&kind),
                JValue::Object(&bytes),
            ],
        )?;
        Ok(())
    })
    .map_err(|error| refused(&error))
}
