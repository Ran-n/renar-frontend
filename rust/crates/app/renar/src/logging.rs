/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 20:18:01.624876
+ Revised: 	2026/12/28 05:36:11.270720
*/

//! The log of a Windows release, which has no terminal to write to: `renar.log` in the app's own folder, and the one
//! before it once that is full. While it can't become that one (another program holds either) it goes on, up to a limit.
//! `LOG_LEVEL` sets how much is told (`info` unless set). Other builds write to the
//! terminal, or to Android's log.

use std::fs::{self, File, OpenOptions};
use std::io::{self, Write};
use std::path::{Path, PathBuf};
use std::sync::Mutex;

use tracing_subscriber::EnvFilter;

const NAME: &str = "renar.log";
const BEFORE: &str = "renar.old.log";
/// A log this long becomes the one before.
const FULL: u64 = 1 << 20;
/// One that couldn't is tried again after this much more.
const MORE: u64 = 1 << 16;
/// One this long that still can't is emptied, or takes no more lines.
const MOST: u64 = 4 * FULL;

/// The file, how long it is, and how long it may get before it is put aside.
struct Log {
    folder: PathBuf,
    file: File,
    written: u64,
    room: u64,
}

impl Log {
    fn open(folder: &Path) -> io::Result<Self> {
        fs::create_dir_all(folder)?;
        let file = OpenOptions::new()
            .create(true)
            .append(true)
            .open(folder.join(NAME))?;
        let written = file.metadata()?.len();
        let folder = folder.to_owned();
        Ok(Self {
            folder,
            file,
            written,
            room: FULL,
        })
    }

    fn start_over(&mut self) -> io::Result<()> {
        match fs::rename(self.folder.join(NAME), self.folder.join(BEFORE)) {
            // put aside before, and then no new one could be opened
            Err(error) if error.kind() == io::ErrorKind::NotFound => {}
            put_aside => put_aside?,
        }
        *self = Self::open(&self.folder)?;
        Ok(())
    }

    fn empty(&mut self) -> io::Result<()> {
        File::create(self.folder.join(NAME))?;
        *self = Self::open(&self.folder)?;
        Ok(())
    }

    /// Whether another line may be written, after putting a full file aside.
    fn has_room(&mut self) -> bool {
        if self.written < self.room {
            return true;
        }
        let Err(error) = self.start_over() else {
            return true;
        };
        if self.written >= MOST {
            return self.empty().is_ok();
        }
        self.room = (self.written + MORE).min(MOST);
        // straight to the file: this is the log
        let said = writeln!(self.file, "the full log can't be put aside: {error}");
        said.is_ok()
    }
}

impl Write for Log {
    fn write(&mut self, text: &[u8]) -> io::Result<usize> {
        if !self.has_room() {
            return Ok(text.len()); // lost: there is nowhere to say so
        }
        let count = self.file.write(text)?;
        self.written += count as u64;
        Ok(count)
    }

    fn flush(&mut self) -> io::Result<()> {
        self.file.flush()
    }
}

/// Writes the log from now on. Without a folder for it the app runs without one: there is nowhere to say so.
pub fn start() {
    let Some(log) = renar_platform_settings::data_folder().and_then(|at| Log::open(&at).ok())
    else {
        return;
    };
    let level = std::env::var("LOG_LEVEL").unwrap_or_else(|_| "info".to_owned());
    let filter = EnvFilter::try_new(level).unwrap_or_else(|_| EnvFilter::new("info"));
    let log = tracing_subscriber::fmt()
        .with_env_filter(filter)
        .with_ansi(false)
        .with_writer(Mutex::new(log));
    if let Err(error) = log.try_init() {
        tracing::warn!(%error, "another log is in place already");
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_full_log_becomes_the_one_before() {
        let folder = tempfile::tempdir().expect("a folder");
        let mut log = Log::open(folder.path()).expect("a log");
        log.write_all(b"old\n").expect("written");
        log.written = FULL;
        log.write_all(b"new\n").expect("written");
        log.write_all(b"newer\n").expect("written");
        let read = |name: &str| fs::read_to_string(folder.path().join(name)).expect("a log");
        assert_eq!(read(BEFORE), "old\n");
        assert_eq!(read(NAME), "new\nnewer\n");
    }

    /// A log as long as `written` whose place for the one before is taken, so it can't be put aside.
    fn stuck(folder: &Path, written: u64) -> Log {
        fs::create_dir(folder.join(BEFORE)).expect("a folder where the file would go");
        let mut log = Log::open(folder).expect("a log");
        log.write_all(b"old\n").expect("written");
        log.written = written;
        log
    }

    #[test]
    fn a_full_log_that_can_not_be_put_aside_goes_on_and_is_put_aside_later() {
        let folder = tempfile::tempdir().expect("a folder");
        let read = |name: &str| fs::read_to_string(folder.path().join(name)).expect("a log");
        let mut log = stuck(folder.path(), FULL);
        log.write_all(b"one\n").expect("written");
        log.write_all(b"two\n").expect("written");
        let text = read(NAME);
        assert!(text.starts_with("old\n") && text.ends_with("one\ntwo\n"));
        assert_eq!(text.lines().count(), 4, "why is said once: {text}");
        fs::remove_dir(folder.path().join(BEFORE)).expect("gone");
        log.write_all(b"three\n").expect("written");
        assert!(
            !folder.path().join(BEFORE).exists(),
            "not tried at each line"
        );
        log.written += MORE;
        log.write_all(b"new\n").expect("written");
        assert!(read(BEFORE).ends_with("three\n"));
        assert_eq!(read(NAME), "new\n");
    }

    #[test]
    fn a_log_that_is_never_put_aside_does_not_grow_without_end() {
        let folder = tempfile::tempdir().expect("a folder");
        let mut log = stuck(folder.path(), MOST);
        log.write_all(b"new\n").expect("written");
        let text = fs::read_to_string(folder.path().join(NAME)).expect("a log");
        assert_eq!(text, "new\n");
    }

    #[test]
    fn a_log_put_aside_with_no_new_one_opened_is_followed_by_one() {
        let folder = tempfile::tempdir().expect("a folder");
        let mut log = Log::open(folder.path()).expect("a log");
        fs::rename(folder.path().join(NAME), folder.path().join(BEFORE)).expect("put aside");
        log.written = FULL;
        log.write_all(b"new\n").expect("written");
        let text = fs::read_to_string(folder.path().join(NAME)).expect("a log");
        assert_eq!(text, "new\n");
    }

    #[test]
    fn a_log_goes_on_after_a_restart() {
        let folder = tempfile::tempdir().expect("a folder");
        for line in ["one\n", "two\n"] {
            let mut log = Log::open(folder.path()).expect("a log");
            log.write_all(line.as_bytes()).expect("written");
        }
        let text = fs::read_to_string(folder.path().join(NAME)).expect("a log");
        assert_eq!(text, "one\ntwo\n");
    }
}
