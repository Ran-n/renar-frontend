/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:55:24.549119
+ Revised: 	2026/12/24 23:00:20.490220
*/

//! Requests the person answers later: the activity opens something (the document picker, the barcode camera), and its
//! native method `answer` (packaging/android/MainActivity.kt) brings back what came of it.

use std::collections::HashMap;
use std::ffi::c_void;
use std::sync::{LazyLock, Mutex, MutexGuard, PoisonError};

use futures_channel::oneshot;
use jni::objects::{JByteArray, JObject, JString};
use jni::sys::jlong;
use jni::{JNIEnv, NativeMethod};

use crate::bridge::{JniError, with_activity};

/// What came of a request. Both empty when the person closed it.
#[derive(Debug, Default, Clone, PartialEq, Eq)]
pub struct Answer {
    /// A picked file's name, or the barcode read.
    pub text: Option<String>,
    /// A picked file's contents.
    pub bytes: Option<Vec<u8>>,
}

type Reply = Result<Answer, JniError>;

#[derive(Default)]
struct Waiting {
    last: jlong,
    senders: HashMap<jlong, oneshot::Sender<Reply>>,
}

static WAITING: LazyLock<Mutex<Waiting>> = LazyLock::new(Mutex::default);

fn waiting() -> MutexGuard<'static, Waiting> {
    WAITING.lock().unwrap_or_else(PoisonError::into_inner)
}

/// Asks the activity through `open`, which gets the request's number to pass on, and waits for its answer.
///
/// # Errors
/// [`JniError`] when the activity couldn't be asked, or says why it failed.
pub async fn request(
    open: impl FnOnce(&mut JNIEnv, &JObject, jlong) -> Result<(), JniError>,
) -> Reply {
    let (sender, receiver) = oneshot::channel();
    let id = {
        let mut waiting = waiting();
        waiting.last += 1;
        let id = waiting.last;
        waiting.senders.insert(id, sender);
        id
    };
    let asked = with_activity(|env, activity| {
        listen(env, activity)?;
        open(env, activity, id)
    });
    if let Err(error) = asked {
        waiting().senders.remove(&id);
        return Err(error);
    }
    receiver
        .await
        .unwrap_or_else(|_| Err(JniError("the request was dropped".into())))
}

/// Gives the activity's class its `answer`; again is harmless.
fn listen(env: &mut JNIEnv, activity: &JObject) -> Result<(), JniError> {
    let class = env.get_object_class(activity)?;
    let method = NativeMethod {
        name: "answer".into(),
        sig: "(JLjava/lang/String;[BLjava/lang/String;)V".into(),
        fn_ptr: answer as *mut c_void,
    };
    Ok(env.register_native_methods(class, &[method])?)
}

extern "system" fn answer(
    mut env: JNIEnv,
    _activity: JObject,
    id: jlong,
    text: JString,
    bytes: JByteArray,
    error: JString,
) {
    let reply = read(&mut env, &text, &bytes, &error);
    let Some(sender) = waiting().senders.remove(&id) else {
        tracing::warn!(id, "an answer nobody waits for");
        return;
    };
    if sender.send(reply).is_err() {
        tracing::info!(id, "the screen that asked is gone");
    }
}

fn read(env: &mut JNIEnv, text: &JString, bytes: &JByteArray, error: &JString) -> Reply {
    if let Some(why) = string(env, error)? {
        return Err(JniError(why));
    }
    let text = string(env, text)?;
    let bytes = if bytes.is_null() {
        None
    } else {
        Some(env.convert_byte_array(bytes)?)
    };
    Ok(Answer { text, bytes })
}

fn string(env: &mut JNIEnv, value: &JString) -> Result<Option<String>, JniError> {
    if value.is_null() {
        return Ok(None);
    }
    Ok(Some(env.get_string(value)?.into()))
}
