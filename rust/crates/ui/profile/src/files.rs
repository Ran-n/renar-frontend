/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:32.727043
+ Revised: 	2026/12/25 14:19:36.344757
*/

//! Taking a file the reader picks and saving one where they choose, with what is said when it can't be done.

use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU32, Ordering};
use std::{fs, io};

use dioxus::core::spawn_forever;
use renar_model_i18n::fill;
use renar_platform_files::{File, FileError, Saved, pick, save};
use renar_platform_settings::cache_folder;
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

/// Lets the reader choose where `file`, of the MIME type `kind`, goes. Closing the dialog is no failure.
///
/// # Errors
/// The line to show.
pub async fn save_file(file: File, kind: &'static str, words: Words) -> Result<(), String> {
    let (done, answer) = futures_channel::oneshot::channel();
    // not the screen's own work: leaving it must neither cut the copy short nor leave the file in the cache
    spawn_forever(async move {
        let saved = save_through_cache(file, kind).await;
        if done.send(saved).is_err() {
            tracing::info!("the screen that saved a file is gone");
        }
    });
    match answer.await {
        Ok(Some(_)) => Ok(()),
        _ => Err(words.tr("Could not save the file").to_owned()),
    }
}

/// The system copies a file, so `file` is one in the cache folder until it has. `None` when it failed (logged).
async fn save_through_cache(file: File, kind: &str) -> Option<Saved> {
    let folder = cache_folder()?.join("saving");
    let File { name, bytes } = file;
    let path = aside(move || write_in(&folder, &bytes))
        .await?
        .inspect_err(|error| tracing::warn!(%error, "a file to save couldn't be written"))
        .ok()?;
    let saved = save(&path, &name, kind).await;
    if let Err(error) = fs::remove_file(&path) {
        tracing::warn!(%error, "a saved file's copy couldn't be deleted");
    }
    saved
        .inspect_err(|error| tracing::warn!(%error, "a file couldn't be saved"))
        .ok()
}

/// Writes `bytes` to a file of its own in `folder`. Its name is a number: the reader's can hold what no path may.
fn write_in(folder: &Path, bytes: &[u8]) -> io::Result<PathBuf> {
    static LAST: AtomicU32 = AtomicU32::new(0);
    fs::create_dir_all(folder)?;
    let number = LAST.fetch_add(1, Ordering::Relaxed);
    let path = folder.join(number.to_string());
    fs::write(&path, bytes).inspect_err(|_| drop(fs::remove_file(&path)))?;
    Ok(path)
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

#[cfg(test)]
mod tests {
    use std::fs;

    use super::write_in;

    #[test]
    fn two_files_saved_at_once_never_share_a_path() {
        let folder = std::env::temp_dir().join(format!("renar-saving-{}", std::process::id()));
        let [one, two] = [b"one", b"two"].map(|bytes| write_in(&folder, bytes).expect("written"));
        assert_eq!(fs::read(one).expect("there"), b"one");
        assert_eq!(fs::read(two).expect("there"), b"two");
        fs::remove_dir_all(folder).expect("deleted");
    }
}
