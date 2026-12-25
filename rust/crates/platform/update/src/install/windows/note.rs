/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:27.997311
+ Revised: 	2026/12/25 14:19:27.997311
*/

//! The note that a setup was started. The setup deletes it when it finishes (an administrator's leaves it to the app:
//! the version then running tells). A note still there when the old version starts again means the setup stopped.

use std::io;
use std::path::{Path, PathBuf};
use std::time::{Duration, Instant};

use super::files::{discard, read_plain, write_fresh};
use super::process::runs_since;
use super::record::same_folder;
use super::setup::ADMIN_PID;
use crate::install::PENDING_NOTE;
use crate::version::{is_newer, parts};

/// The longest note read; one is a few short lines.
const LONGEST: u64 = 8 << 10;
/// How long a start waits for a setup at work: one that stopped opens the app just before it ends.
const LAST_MOMENTS: Duration = Duration::from_secs(3);

/// What a note says.
#[derive(Debug, Clone, PartialEq, Eq)]
pub(super) struct Pending {
    /// The version the setup installs.
    pub(super) version: String,
    /// The folder of the copy it updates: every copy of a user's shares the downloads folder.
    pub(super) home: PathBuf,
    /// The setup's log.
    pub(super) log: PathBuf,
    /// The setup's process, once it was started.
    pub(super) process: Option<u32>,
}

impl Pending {
    fn text(&self) -> String {
        let process = self.process.map(|id| id.to_string()).unwrap_or_default();
        format!(
            "{}\n{}\n{}\n{process}\n",
            self.version,
            self.home.display(),
            self.log.display()
        )
    }

    fn parse(text: &str) -> Option<Self> {
        let mut lines = text.lines().map(str::trim);
        let version = lines.next().filter(|version| parts(version).is_some())?;
        let mut path = || {
            lines
                .next()
                .filter(|line| !line.is_empty())
                .map(PathBuf::from)
        };
        let (home, log) = (path()?, path()?);
        Some(Self {
            version: version.to_owned(),
            home,
            log,
            process: lines.next().and_then(|line| line.parse().ok()),
        })
    }

    /// Writes it to `note`.
    pub(super) fn write(&self, note: &Path) -> io::Result<()> {
        write_fresh(note, self.text().as_bytes())
    }

    /// Whether the setup it is about, whose note is `note`, is still at work.
    fn at_work(&self, note: &Path) -> bool {
        self.process.is_some_and(|id| runs_since(id, note))
            || administrators_at_work(&self.home.join(ADMIN_PID))
    }
}

/// Whether the administrator's setup whose process id is in `file` is still at work.
pub(super) fn administrators_at_work(file: &Path) -> bool {
    let id = read_text(file).and_then(|text| text.trim().parse().ok());
    id.is_some_and(|id| runs_since(id, file))
}

/// The text of `file`; `None` when there is none, or it can't be read (logged).
fn read_text(file: &Path) -> Option<String> {
    match read_plain(file, LONGEST) {
        Ok(bytes) => Some(String::from_utf8_lossy(&bytes).into_owned()),
        Err(error) if error.kind() == io::ErrorKind::NotFound => None,
        Err(error) => {
            tracing::warn!(%error, "a setup's note couldn't be read");
            None
        }
    }
}

/// Whether a setup that `downloads` has a note of is at work now.
pub(super) fn setup_at_work(downloads: &Path) -> bool {
    let note = downloads.join(PENDING_NOTE);
    let pending = read_text(&note).and_then(|text| Pending::parse(&text));
    pending.is_some_and(|pending| pending.at_work(&note))
}

/// The version whose setup stopped before it finished, for the copy in `home` at version `running`. Its note is
/// deleted, so it is told once. A note of another copy, or of a setup still at work, stays.
pub(super) fn stopped(downloads: &Path, home: &Path, running: &str) -> Option<String> {
    stopped_within(LAST_MOMENTS, downloads, home, running)
}

fn stopped_within(wait: Duration, downloads: &Path, home: &Path, running: &str) -> Option<String> {
    let note = downloads.join(PENDING_NOTE);
    let text = read_text(&note)?;
    let Some(pending) = Pending::parse(&text) else {
        tracing::warn!("the setup's note can't be understood: it is deleted");
        discard(&note);
        return None;
    };
    if !same_folder(&pending.home, home) {
        return None;
    }
    if !is_newer(&pending.version, running) {
        tracing::info!(version = %pending.version, "the update was installed");
        discard(&note);
        return None;
    }
    if still_after(wait, || pending.at_work(&note)) {
        tracing::info!(version = %pending.version, "the setup is still at work: its note stays");
        return None;
    }
    discard(&note);
    let log = pending.log.display();
    tracing::error!(version = %pending.version, %log, "the setup stopped before it finished");
    Some(pending.version)
}

/// Whether `holds` still does after at most `wait`.
fn still_after(wait: Duration, holds: impl Fn() -> bool) -> bool {
    let end = Instant::now() + wait;
    while holds() {
        if Instant::now() >= end {
            return true;
        }
        std::thread::sleep(Duration::from_millis(50));
    }
    false
}

#[cfg(test)]
mod tests;
