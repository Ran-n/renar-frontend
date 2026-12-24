/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:55:24.704829
+ Revised: 	2026/12/24 23:00:20.794947
*/

//! Android, through the activity's `pickFile` and `shareFile` (packaging/android/MainActivity.kt).

use jni::objects::JValue;
use renar_platform_android::{Answer, JniError, request, with_activity};

use crate::{File, FileError};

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
