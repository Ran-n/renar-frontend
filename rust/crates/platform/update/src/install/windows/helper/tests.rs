/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:27.902921
+ Revised: 	2026/12/25 14:19:27.902921
*/

//! The administrator's checks, on scratch folders and without administrator rights: no setup is ever started.

use tempfile::TempDir;

use super::*;
use crate::signature::minisign::testing::{key_pair, sign};
use crate::target::setup_name;

const SETUP: &[u8] = b"the bytes of the new setup";

/// The program's folder and the downloads folder, with a signed setup of 0.32.0 in it.
struct Scene {
    home: TempDir,
    downloads: TempDir,
    key: PublicKey,
}

impl Scene {
    fn new() -> Self {
        let scratch = || tempfile::tempdir().expect("a scratch folder");
        let (home, downloads) = (scratch(), scratch());
        let (secret, key) = key_pair(5);
        let digests = hashes::of(SETUP);
        let statement = Statement {
            version: "0.32.0".into(),
            file: setup_name("0.32.0"),
            blake3: digests.blake3,
        };
        let scene = Self {
            home,
            downloads,
            key,
        };
        let signature = sign(&secret, &digests.blake2b, &statement);
        std::fs::write(scene.setup(), SETUP).expect("written");
        std::fs::write(beside(&scene.setup(), SIGNATURE), signature).expect("written");
        scene
    }

    fn setup(&self) -> PathBuf {
        self.downloads.path().join(setup_name("0.32.0"))
    }

    /// What the helper of a copy at version `running` answers for `setup`.
    fn install(&self, setup: &Path, running: &str) -> Result<(), String> {
        let helper = Helper {
            home: self.home.path(),
            keys: &[self.key],
            running,
            start: starts,
            delete_at_restart: |_| Ok(()),
        };
        helper.install(setup)
    }

    /// The files in the program's folder.
    fn left(&self) -> usize {
        std::fs::read_dir(self.home.path())
            .expect("the program's folder")
            .count()
    }
}

/// Starts nothing: it checks what would have run, and answers with this process, which is still at work.
fn starts(setup: &Path, arguments: &[String], temp: Option<&Path>) -> io::Result<u32> {
    let home = setup.parent().expect("beside the program");
    assert_eq!(std::fs::read(setup)?, SETUP);
    assert!(temp.is_some_and(|temp| temp.starts_with(home) && temp.is_dir()));
    assert!(arguments.contains(&"/ALLUSERS".to_owned()));
    assert!(arguments.contains(&format!("/DIR={}", home.display())));
    Ok(std::process::id())
}

#[test]
fn a_signed_newer_setup_is_copied_beside_the_program_and_started_once() {
    let scene = Scene::new();
    assert_eq!(scene.install(&scene.setup(), "0.31.0"), Ok(()));
    let process = std::fs::read_to_string(scene.home.path().join(ADMIN_PID)).expect("written");
    assert_eq!(process, std::process::id().to_string());
    let again = scene.install(&scene.setup(), "0.31.0");
    assert!(again.is_err_and(|why| why.contains("another setup is at work")));
}

#[test]
fn a_setup_that_is_not_newer_is_refused() {
    let scene = Scene::new();
    for running in ["0.32.0", "0.33.0"] {
        assert!(scene.install(&scene.setup(), running).is_err(), "{running}");
    }
    assert_eq!(scene.left(), 0);
}

#[test]
fn changed_bytes_are_refused() {
    let scene = Scene::new();
    std::fs::write(scene.setup(), b"other bytes").expect("written");
    assert!(scene.install(&scene.setup(), "0.31.0").is_err());
    assert_eq!(scene.left(), 0);
}

#[test]
fn a_genuine_setup_under_another_versions_name_is_refused() {
    let scene = Scene::new();
    let renamed = scene.downloads.path().join(setup_name("0.40.0"));
    std::fs::copy(scene.setup(), &renamed).expect("copied");
    std::fs::copy(
        beside(&scene.setup(), SIGNATURE),
        beside(&renamed, SIGNATURE),
    )
    .expect("copied");
    assert!(scene.install(&renamed, "0.31.0").is_err());
    let odd = scene.downloads.path().join("setup.exe");
    std::fs::copy(scene.setup(), &odd).expect("copied");
    assert!(scene.install(&odd, "0.31.0").is_err());
    assert_eq!(scene.left(), 0);
}

#[test]
fn a_strangers_signature_or_none_is_refused() {
    let stranger = Scene {
        key: key_pair(9).1,
        ..Scene::new()
    };
    assert!(stranger.install(&stranger.setup(), "0.31.0").is_err());
    let unsigned = Scene::new();
    std::fs::remove_file(beside(&unsigned.setup(), SIGNATURE)).expect("deleted");
    assert!(unsigned.install(&unsigned.setup(), "0.31.0").is_err());
    assert_eq!(stranger.left() + unsigned.left(), 0);
}

#[test]
fn only_the_helpers_own_argument_keeps_the_app_from_opening() {
    let answer = |arguments: &[&str]| answer(arguments.iter().map(OsString::from));
    assert_eq!(answer(&[]), None);
    assert_eq!(answer(&["--something-else"]), None);
    assert_eq!(answer(&[INSTALL_FLAG]), Some(FAILED));
}
