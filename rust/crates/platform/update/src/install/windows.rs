/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:27.672030
+ Revised: 	2026/12/27 20:18:02.486089
*/

//! Windows: an installed copy updates through its setup (packaging/windows/renar.iss), so the shortcuts, the
//! uninstaller and Windows' list of apps are renewed with the program. The setup runs without a window: it waits for
//! this copy to close, installs, and opens the app again, finished or not. A note tells the next start of one that
//! stopped.
//!
//! One user's own copy starts the setup itself, and then closes. A copy for all users needs an administrator: the app
//! runs its own program again with those rights ([`helper`]) while it is still open, so a user who says no to Windows'
//! question has lost nothing. A portable copy has no installer to update it.

mod elevate;
mod files;
mod helper;
mod mark;
mod note;
mod process;
mod record;
mod setup;
mod single;

use std::io;
use std::path::{Path, PathBuf};

use windows_sys::Win32::Foundation::ERROR_CANCELLED;

pub use helper::{INSTALL_FLAG, answer as answer_as_helper};
pub use mark::hold as mark_as_running;
pub use record::{APP_ID, InstalledFor, this_copy};
pub use single::may_open;

use super::{Handed, LOG, PENDING_NOTE, SIGNATURE};
use crate::release::Offer;
use crate::signature::hashes::of_file;
use crate::target::VERSION;
use elevate::Elevate;
use files::{beside, discard, write_fresh};
use note::{Pending, setup_at_work};
use setup::{ADMIN_SETUP, Run, Start};

/// A verified setup in the downloads folder, and the copy it updates.
struct Update<'a> {
    setup: &'a Path,
    offer: &'a Offer,
    home: PathBuf,
}

/// Starts the setup at `setup`, verified to be `offer`'s, for this copy. After [`Handed::Closing`] the app must close:
/// the setup waits for that.
#[must_use]
pub fn run_setup(setup: &Path, offer: &Offer) -> Handed {
    let (Some(home), Some(installed_for)) = (record::home(), this_copy()) else {
        return Handed::Error("a portable copy has no installer to update it".into());
    };
    let update = Update { setup, offer, home };
    let handed = match installed_for {
        InstalledFor::OneUser => update.as_this_user(setup::start),
        InstalledFor::AllUsers => update.as_administrator(elevate::run),
    };
    match handed {
        Ok(()) => {
            tracing::info!(version = %offer.version, "the update's setup was started");
            Handed::Closing
        }
        Err(error) if is_refusal(&error) => {
            tracing::info!("the user didn't give administrator rights: nothing changed");
            Handed::Declined
        }
        Err(error) => {
            tracing::error!(%error, "the update's setup couldn't be started");
            Handed::Error(error.to_string())
        }
    }
}

/// Whether the user said no to Windows' question for administrator rights.
fn is_refusal(error: &io::Error) -> bool {
    error.raw_os_error() == Some(ERROR_CANCELLED.cast_signed())
}

impl Update<'_> {
    fn note(&self) -> PathBuf {
        self.setup.with_file_name(PENDING_NOTE)
    }

    fn pending(&self, log: PathBuf) -> Pending {
        Pending {
            version: self.offer.version.clone(),
            home: self.home.clone(),
            log,
            process: None,
        }
    }

    /// Starts the setup with this user's rights. It is read again just before, so a file changed since the check is
    /// never run. The note is written first: the setup deletes it when it finishes.
    fn as_this_user(&self, start: Start) -> io::Result<()> {
        if self.setup.parent().is_some_and(setup_at_work) {
            return Err(io::Error::other("another setup is at work"));
        }
        if !of_file(self.setup)?
            .blake3
            .eq_ignore_ascii_case(&self.offer.blake3)
        {
            return Err(io::Error::other(
                "the downloaded setup changed after it was checked",
            ));
        }
        let (log, note) = (beside(self.setup, LOG), self.note());
        let run = Run {
            home: &self.home,
            log: &log,
            note: &note,
            installed_for: InstalledFor::OneUser,
        };
        let pending = self.pending(log.clone());
        pending.write(&note)?;
        let process = start(self.setup, &run.arguments(), None).inspect_err(|_| discard(&note))?;
        self.write_note(&Pending {
            process: Some(process),
            ..pending
        });
        Ok(())
    }

    /// Has this program's own run as an administrator check the setup again and start it. The note is written only
    /// after that: an app closed while Windows still asks must not leave one behind.
    fn as_administrator(&self, elevate: Elevate) -> io::Result<()> {
        let signature = beside(self.setup, SIGNATURE);
        write_fresh(&signature, self.offer.signature.as_bytes())?;
        // a path can't hold a quote, and a file's doesn't end in a backslash: it needs no more than the quotes
        let parameters = format!("{INSTALL_FLAG} \"{}\"", self.setup.display());
        let ended = std::env::current_exe().and_then(|program| elevate(&program, &parameters));
        discard(&signature);
        if ended?.cast_signed() != helper::STARTED {
            return Err(io::Error::other(helper::last_reason(&self.home)));
        }
        self.write_note(&self.pending(self.home.join(format!("{ADMIN_SETUP}.log"))));
        Ok(())
    }

    /// Writes the note of a setup that was started. It runs all the same without one: only the word of its stopping
    /// would be lost.
    fn write_note(&self, pending: &Pending) {
        if let Err(error) = pending.write(&self.note()) {
            tracing::warn!(%error, "the setup's start couldn't be noted");
        }
    }
}

/// The version whose setup stopped before it finished, from the note in `downloads`; told once.
#[must_use]
pub fn stopped_setup(downloads: &Path) -> Option<String> {
    note::stopped(downloads, &record::home()?, VERSION)
}

#[cfg(test)]
mod tests;
