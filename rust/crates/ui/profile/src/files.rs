/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:32.727043
+ Revised: 	2026/12/25 02:50:32.727043
*/

//! Taking a file the reader picks, with what is said when it can't be used.

use renar_model_i18n::fill;
use renar_platform_files::{File, FileError, pick};
use renar_ui_shared::Words;

/// The pictures the server takes.
pub const IMAGES: [&str; 3] = ["image/png", "image/jpeg", "image/webp"];
const MEGABYTE: usize = 1024 * 1024;
/// The largest file the server takes: a bigger one would only fill the phone's memory.
const LARGEST: usize = 200 * MEGABYTE;

/// Lets the reader pick one file of `kinds`. `None` when they closed the picker; what to tell them when the file is no
/// good.
///
/// # Errors
/// The line to show.
pub async fn pick_file(kinds: &[&str], words: Words) -> Result<Option<File>, String> {
    match pick(kinds, LARGEST).await {
        Ok(Some(file)) if file.bytes.is_empty() => Err(words.tr("That file is empty").to_owned()),
        Ok(file) => Ok(file),
        Err(error) => {
            tracing::warn!(%error, "no file could be taken");
            Err(refusal(&error, words))
        }
    }
}

fn refusal(error: &FileError, words: Words) -> String {
    match error {
        FileError::TooLarge(limit) => fill(
            words.tr("That file is too large (over {mb} MB)"),
            &[("mb", &(limit / MEGABYTE).to_string())],
        ),
        FileError::System(_) => words.tr("Could not read that file").to_owned(),
        FileError::Unsupported => words.tr("Something went wrong").to_owned(),
    }
}

/// Runs `work`, which takes a while, without holding the screen. `None` when it broke.
pub async fn aside<T: Send + 'static>(work: impl FnOnce() -> T + Send + 'static) -> Option<T> {
    let (done, answer) = futures_channel::oneshot::channel();
    std::thread::spawn(move || drop(done.send(work())));
    answer
        .await
        .inspect_err(|_| tracing::error!("work outside the screen broke"))
        .ok()
}
