/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:28.176382
+ Revised: 	2026/12/25 14:19:28.176382
*/

//! One silent run of the setup: the switches that match packaging/windows/renar.iss and update.iss, the names of what
//! it leaves, and its start.

use std::io;
use std::os::windows::process::CommandExt;
use std::path::Path;
use std::process::{Command, Stdio};

use super::record::InstalledFor;

const DETACHED_PROCESS: u32 = 0x0000_0008;
const CREATE_NEW_PROCESS_GROUP: u32 = 0x0000_0200;
/// No window, no question (an error ends it instead), and Windows is never restarted.
const SILENT: [&str; 3] = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"];
/// How long the setup waits for the closing copy, in seconds; past it the setup stops with nothing changed.
const QUIT_WAIT: u32 = 60;

/// What the name of an administrator's copy of the setup, and of its log, begins with, in the program's folder.
/// Nothing of an administrator's goes to the downloads folder: any program of the user's could make a link of it.
pub(super) const ADMIN_SETUP: &str = "renar-update-setup";
/// The process id of an administrator's setup, in the same place. The setup deletes it as it ends.
pub(super) const ADMIN_PID: &str = "renar-setup.pid";
/// The folder an administrator's setup unpacks itself in, in the same place.
pub(super) const ADMIN_TEMP: &str = "renar-update-temp";
/// Why an administrator's run stopped, in the same place, for the app's log.
pub(super) const ADMIN_REASON: &str = "renar-update.reason";

/// One run of the setup.
#[derive(Debug, Clone, Copy)]
pub(super) struct Run<'a> {
    /// The folder the installed copy is in.
    pub(super) home: &'a Path,
    /// Where the setup writes its log.
    pub(super) log: &'a Path,
    /// The file the setup deletes when it finishes. With one, it opens the app again at its end.
    pub(super) note: &'a Path,
    /// Said to the setup: with a copy for one user beside one for all, it would take its default for either.
    pub(super) installed_for: InstalledFor,
}

impl Run<'_> {
    /// The setup's command line.
    pub(super) fn arguments(&self) -> Vec<String> {
        let mode = match self.installed_for {
            InstalledFor::OneUser => "/CURRENTUSER",
            InstalledFor::AllUsers => "/ALLUSERS",
        };
        let mut arguments: Vec<String> = SILENT.iter().map(|flag| (*flag).to_owned()).collect();
        arguments.extend([
            mode.to_owned(),
            format!("/DIR={}", self.home.display()),
            format!("/LOG={}", self.log.display()),
            format!("/PENDING={}", self.note.display()),
            format!("/WAITQUIT={QUIT_WAIT}"),
        ]);
        arguments
    }
}

/// Starts a setup with its arguments and, when named, a folder for its temporary files; answers its process id.
/// [`start`] is the real one; the tests' start nothing.
pub(super) type Start = fn(&Path, &[String], Option<&Path>) -> io::Result<u32>;

/// Starts `setup` so that it goes on when this program ends.
pub(super) fn start(setup: &Path, arguments: &[String], temp: Option<&Path>) -> io::Result<u32> {
    let mut command = Command::new(setup);
    command
        .args(arguments)
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .creation_flags(DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP);
    if let Some(temp) = temp {
        command.env("TMP", temp).env("TEMP", temp);
    }
    command.spawn().map(|child| child.id())
}

#[cfg(test)]
mod tests {
    use super::*;

    const SCRIPT: &str = include_str!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../../packaging/windows/renar.iss"
    ));
    const CODE: &str = include_str!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../../../packaging/windows/update.iss"
    ));

    fn run(installed_for: InstalledFor) -> Vec<String> {
        let run = Run {
            home: Path::new(r"C:\Program Files\Renar"),
            log: Path::new(r"C:\cache\setup.log"),
            note: Path::new(r"C:\cache\note.txt"),
            installed_for,
        };
        run.arguments()
    }

    #[test]
    fn the_setup_runs_silent_in_the_copys_own_folder_and_mode() {
        let expected = [
            "/VERYSILENT",
            "/SUPPRESSMSGBOXES",
            "/NORESTART",
            "/CURRENTUSER",
            r"/DIR=C:\Program Files\Renar",
            r"/LOG=C:\cache\setup.log",
            r"/PENDING=C:\cache\note.txt",
            "/WAITQUIT=60",
        ];
        assert_eq!(run(InstalledFor::OneUser), expected);
        assert_eq!(run(InstalledFor::AllUsers)[3], "/ALLUSERS");
    }

    #[test]
    fn the_installer_reads_the_switches_that_are_its_own() {
        for name in ["DIR", "PENDING", "WAITQUIT"] {
            assert!(CODE.contains(&format!("SwitchValue('{name}')")), "{name}");
        }
    }

    #[test]
    fn the_uninstaller_deletes_what_an_administrators_update_leaves() {
        let setups = format!("{ADMIN_SETUP}*");
        for name in [setups.as_str(), ADMIN_PID, ADMIN_TEMP, ADMIN_REASON] {
            assert!(
                SCRIPT.contains(&format!("Name: \"{{app}}\\{name}\"")),
                "{name}"
            );
        }
    }
}
