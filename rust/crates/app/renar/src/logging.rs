/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 20:18:01.624876
+ Revised: 	2026/12/27 20:18:01.624876
*/

//! The log of a Windows release, which has no terminal to write to: `renar.log` in the app's own folder, and the one
//! before it once that is full. `LOG_LEVEL` sets how much is told (`info` unless set). Other builds write to the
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

/// The file, and how long it is.
struct Log {
    folder: PathBuf,
    file: File,
    written: u64,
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
        })
    }

    fn start_over(&mut self) -> io::Result<()> {
        fs::rename(self.folder.join(NAME), self.folder.join(BEFORE))?;
        *self = Self::open(&self.folder)?;
        Ok(())
    }
}

impl Write for Log {
    fn write(&mut self, text: &[u8]) -> io::Result<usize> {
        if self.written >= FULL {
            self.start_over()?;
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
