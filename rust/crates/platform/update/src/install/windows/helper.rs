/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:27.854091
+ Revised: 	2026/12/27 23:00:18.580159
*/

//! The administrator's half of an update for all users: the app runs its own program again, with administrator rights,
//! as `renar --install-update <setup>`, which `main` answers before any window opens.
//!
//! It trusts nothing it is given. The program must be the copy installed for all users. The setup's name must be this
//! system's for a version newer than the running one, and the signature beside it (`<setup>.minisig`) must be by a
//! built-in release key and state that name, that version and the hash of the bytes read. The setup is read once: only
//! the checked bytes are written, beside the program, where nobody but an administrator can change them (outside Program
//! Files the setup sees to that: `KeepToAdministrators` in packaging/windows/update.iss), and run from there. Nothing is written to or deleted from the downloads folder, which any program of the user's can turn into a
//! link.

use std::ffi::OsString;
use std::io;
use std::path::{Path, PathBuf};

use super::SIGNATURE;
use super::files::{beside, delete_at_restart, discard, is_plain_folder, read_plain, write_fresh};
use super::note::administrators_at_work;
use super::record::{InstalledFor, home, this_copy};
use super::setup::{ADMIN_PID, ADMIN_REASON, ADMIN_SETUP, ADMIN_TEMP, Run, Start, start};
use crate::release::MAX_RELEASE_BYTES;
use crate::signature::minisign::{Statement, check_statement};
use crate::signature::{PublicKey, built_in_keys, hashes};
use crate::target::{VERSION, setup_version};
use crate::version::is_newer;

/// The helper's argument; the setup's path follows it.
pub const INSTALL_FLAG: &str = "--install-update";
/// The helper's exit code once the setup was started.
pub(super) const STARTED: i32 = 0;
const FAILED: i32 = 1;
/// The longest signature file read; a real one is about 350 bytes.
const LONGEST_SIGNATURE: u64 = 4 << 10;

/// What the helper trusts, and what it does to Windows.
struct Helper<'a> {
    /// The program's folder.
    home: &'a Path,
    /// The keys a release is signed by.
    keys: &'a [PublicKey],
    /// The version this program is.
    running: &'a str,
    start: Start,
    delete_at_restart: fn(&Path) -> io::Result<()>,
}

/// The exit code when this program was started as the update's helper, or `None` when it wasn't: the app opens. Give
/// it the command line without the program.
#[must_use]
pub fn answer(mut arguments: impl Iterator<Item = OsString>) -> Option<i32> {
    if arguments.next()? != INSTALL_FLAG {
        return None;
    }
    let Some(setup) = arguments.next().map(PathBuf::from) else {
        return Some(FAILED);
    };
    // only the copy for all users has a folder that is safe to write in as an administrator
    let Some(home) = home().filter(|_| this_copy() == Some(InstalledFor::AllUsers)) else {
        return Some(FAILED);
    };
    let reason = home.join(ADMIN_REASON);
    discard(&reason);
    let Err(why) = install_with_built_in_keys(&setup, &home) else {
        return Some(STARTED);
    };
    tracing::error!(%why, "the update's setup wasn't started");
    if let Err(error) = write_fresh(&reason, why.as_bytes()) {
        tracing::warn!(%error, "the reason couldn't be written");
    }
    Some(FAILED)
}

fn install_with_built_in_keys(setup: &Path, home: &Path) -> Result<(), String> {
    let keys = built_in_keys().map_err(|error| error.to_string())?;
    let helper = Helper {
        home,
        keys: &keys,
        running: VERSION,
        start,
        delete_at_restart,
    };
    helper.install(setup)
}

impl Helper<'_> {
    /// Checks the setup and starts a copy of it.
    fn install(&self, setup: &Path) -> Result<(), String> {
        let (version, bytes) = self.checked(setup)?;
        self.start_copy(&version, &bytes)
            .map_err(|error| format!("the setup couldn't be started: {error}"))
    }

    /// The version and the bytes of the setup, once its name and its signature hold.
    fn checked(&self, setup: &Path) -> Result<(String, Vec<u8>), String> {
        let file = setup.file_name().and_then(|name| name.to_str());
        let named = file.and_then(|file| Some((file, setup_version(file)?)));
        let (file, version) = named.ok_or("the file isn't named as this system's setup")?;
        if !is_newer(version, self.running) {
            return Err(format!("{version} isn't newer than {}", self.running));
        }
        let unread =
            |error: io::Error| format!("the setup or its signature can't be used: {error}");
        let folder = setup.parent().unwrap_or(setup);
        if !is_plain_folder(folder).map_err(unread)? {
            return Err("the setup's folder is a link".into());
        }
        let signature = beside(setup, SIGNATURE);
        let signature = read_plain(&signature, LONGEST_SIGNATURE).map_err(unread)?;
        let bytes = read_plain(setup, MAX_RELEASE_BYTES).map_err(unread)?;
        let digests = hashes::of(&bytes);
        let statement = Statement {
            version: version.to_owned(),
            file: file.to_owned(),
            blake3: digests.blake3,
        };
        check_statement(&String::from_utf8_lossy(&signature), &statement, self.keys)
            .and_then(|(signature, key)| signature.check_file(&key, &digests.blake2b))
            .map_err(|error| error.to_string())?;
        Ok((version.to_owned(), bytes))
    }

    /// Writes the checked setup beside the program and starts it. It isn't waited for: it waits for the app to close,
    /// and the app closes after this helper ended.
    fn start_copy(&self, version: &str, bytes: &[u8]) -> io::Result<()> {
        let process_file = self.home.join(ADMIN_PID);
        if administrators_at_work(&process_file) {
            return Err(io::Error::other("another setup is at work"));
        }
        let temp = self.empty_temp()?;
        let copy = self.home.join(format!("{ADMIN_SETUP}-{version}.exe"));
        let run = Run {
            home: self.home,
            log: &self.home.join(format!("{ADMIN_SETUP}.log")),
            note: &process_file,
            installed_for: InstalledFor::AllUsers,
        };
        let process = write_fresh(&copy, bytes)
            .and_then(|()| (self.start)(&copy, &run.arguments(), Some(&temp)))
            .inspect_err(|_| discard(&copy))?;
        if let Err(error) = (self.delete_at_restart)(&copy) {
            tracing::warn!(%error, "the setup's copy stays until the app is uninstalled");
        }
        if let Err(error) = write_fresh(&process_file, process.to_string().as_bytes()) {
            // the setup runs all the same; without it, it only looks stopped if the app is opened meanwhile
            tracing::warn!(%error, "the setup's process id couldn't be written");
        }
        Ok(())
    }

    /// An empty folder beside the program for the setup's temporary files. It starts its second half from there by
    /// path: in the user's own Temp, any program of theirs could put another file in its place.
    fn empty_temp(&self) -> io::Result<PathBuf> {
        let temp = self.home.join(ADMIN_TEMP);
        match std::fs::remove_dir_all(&temp) {
            Err(error) if error.kind() != io::ErrorKind::NotFound => return Err(error),
            _ => std::fs::create_dir(&temp)?,
        }
        Ok(temp)
    }
}

/// The reason the last helper left in `home`, for the log.
pub(super) fn last_reason(home: &Path) -> String {
    read_plain(&home.join(ADMIN_REASON), LONGEST_SIGNATURE).map_or_else(
        |_| "the administrator's run left no reason".to_owned(),
        |bytes| String::from_utf8_lossy(&bytes).into_owned(),
    )
}

#[cfg(test)]
mod tests;
