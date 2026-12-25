/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:28.215381
+ Revised: 	2026/12/25 14:19:28.215381
*/

//! Handing a setup over, with the start and Windows' question played by the tests: nothing is ever run.

use tempfile::TempDir;

use super::*;
use crate::signature::hashes;
use crate::target::setup_name;

const SETUP: &[u8] = b"the bytes of the new setup";

/// A downloads folder with a setup in it, and its offer.
struct Scene {
    downloads: TempDir,
    offer: Offer,
}

impl Scene {
    fn new() -> Self {
        let downloads = tempfile::tempdir().expect("a scratch folder");
        let file = setup_name("0.32.0");
        std::fs::write(downloads.path().join(&file), SETUP).expect("written");
        let offer = Offer {
            version: "0.32.0".into(),
            file,
            size: None,
            sha256: None,
            blake3: hashes::of(SETUP).blake3,
            signature: "the signature".into(),
            address: "https://files.example/setup.exe".into(),
            notes: None,
        };
        Self { downloads, offer }
    }

    fn setup(&self) -> PathBuf {
        self.downloads.path().join(&self.offer.file)
    }

    fn hand<T>(&self, hand: impl FnOnce(&Update) -> T) -> T {
        hand(&Update {
            setup: &self.setup(),
            offer: &self.offer,
            home: self.downloads.path().join("home"),
        })
    }

    fn note(&self) -> Option<String> {
        std::fs::read_to_string(self.downloads.path().join(PENDING_NOTE)).ok()
    }

    fn signature_stays(&self) -> bool {
        beside(&self.setup(), SIGNATURE).exists()
    }
}

#[test]
fn ones_own_setup_starts_with_its_note_already_written() {
    let scene = Scene::new();
    let started = scene.hand(|update| {
        update.as_this_user(|setup, arguments, temp| {
            assert!(setup.with_file_name(PENDING_NOTE).exists());
            assert!(arguments.contains(&"/CURRENTUSER".to_owned()));
            assert_eq!(temp, None);
            Ok(1)
        })
    });
    started.expect("started");
    let note = scene.note().expect("a note");
    assert!(
        note.starts_with("0.32.0\n") && note.ends_with("\n1\n"),
        "{note}"
    );
}

#[test]
fn a_setup_that_does_not_start_leaves_no_note() {
    let scene = Scene::new();
    let started =
        scene.hand(|update| update.as_this_user(|_, _, _| Err(io::Error::other("no room"))));
    assert!(started.is_err());
    assert_eq!(scene.note(), None);
}

#[test]
fn a_setup_changed_since_it_was_checked_never_starts() {
    let scene = Scene::new();
    std::fs::write(scene.setup(), b"other bytes").expect("written");
    let started =
        scene.hand(|update| update.as_this_user(|_, _, _| panic!("a changed setup was started")));
    assert!(started.is_err());
    assert_eq!(scene.note(), None);
}

#[test]
fn an_administrators_run_gets_the_setup_and_its_signature() {
    let scene = Scene::new();
    let handed = scene.hand(|update| {
        update.as_administrator(|_, parameters| {
            let setup = parameters
                .strip_prefix("--install-update \"")
                .and_then(|rest| rest.strip_suffix('"'))
                .expect("the setup in quotes");
            let signature = std::fs::read(beside(Path::new(setup), SIGNATURE)).expect("there");
            assert_eq!(signature, b"the signature");
            Ok(0)
        })
    });
    handed.expect("handed over");
    assert!(
        scene
            .note()
            .is_some_and(|note| note.starts_with("0.32.0\n"))
    );
    assert!(!scene.signature_stays());
}

#[test]
fn a_user_who_says_no_has_lost_nothing() {
    let scene = Scene::new();
    let handed = scene.hand(|update| {
        update.as_administrator(|_, _| {
            Err(io::Error::from_raw_os_error(ERROR_CANCELLED.cast_signed()))
        })
    });
    assert!(handed.is_err_and(|error| is_refusal(&error)));
    assert_eq!(scene.note(), None);
    assert!(!scene.signature_stays());
}

#[test]
fn a_helper_that_refused_is_a_failure_without_a_note() {
    let scene = Scene::new();
    let handed = scene.hand(|update| update.as_administrator(|_, _| Ok(1)));
    assert!(handed.is_err_and(|error| !is_refusal(&error)));
    assert_eq!(scene.note(), None);
}
