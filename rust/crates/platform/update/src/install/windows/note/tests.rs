/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:28.043275
+ Revised: 	2026/12/25 14:19:28.043275
*/

//! What a setup's note tells at the next start.

use tempfile::TempDir;

use super::*;

const HOME: &str = r"C:\Program Files\Renar";

fn pending() -> Pending {
    Pending {
        version: "0.32.0".into(),
        home: HOME.into(),
        log: r"C:\cache\setup.log".into(),
        process: None,
    }
}

/// A downloads folder with the note `text`.
fn noted(text: &str) -> TempDir {
    let folder = tempfile::tempdir().expect("a scratch folder");
    std::fs::write(folder.path().join(PENDING_NOTE), text).expect("written");
    folder
}

fn told(folder: &TempDir, home: &str, running: &str) -> Option<String> {
    stopped_within(Duration::ZERO, folder.path(), Path::new(home), running)
}

fn note_stays(folder: &TempDir) -> bool {
    folder.path().join(PENDING_NOTE).exists()
}

#[test]
fn a_note_reads_back_as_it_was_written() {
    let started = Pending {
        process: Some(4242),
        ..pending()
    };
    for note in [pending(), started] {
        assert_eq!(Pending::parse(&note.text()), Some(note));
    }
    for text in ["", "0.32.0", "x\nhome\nlog", "0.32.0\nhome\n\n"] {
        assert_eq!(Pending::parse(text), None, "{text:?}");
    }
}

#[test]
fn a_note_the_old_version_finds_means_the_setup_stopped_and_is_told_once() {
    let folder = noted(&pending().text());
    assert_eq!(told(&folder, HOME, "0.31.0").as_deref(), Some("0.32.0"));
    assert_eq!(told(&folder, HOME, "0.31.0"), None);
}

#[test]
fn a_note_the_new_version_finds_is_only_deleted() {
    let folder = noted(&pending().text());
    assert_eq!(told(&folder, HOME, "0.32.0"), None);
    assert!(!note_stays(&folder));
}

#[test]
fn another_copys_note_is_left_to_it() {
    let folder = noted(&pending().text());
    assert_eq!(told(&folder, r"D:\Renar", "0.31.0"), None);
    assert!(note_stays(&folder));
}

#[test]
fn a_setup_still_at_work_has_not_stopped() {
    let at_work = Pending {
        process: Some(std::process::id()),
        ..pending()
    };
    let folder = noted(&at_work.text());
    assert!(setup_at_work(folder.path()));
    assert_eq!(told(&folder, HOME, "0.31.0"), None);
    assert!(note_stays(&folder));
}

#[test]
fn a_damaged_note_is_deleted_and_tells_nothing() {
    let folder = noted("not a note");
    assert_eq!(told(&folder, HOME, "0.31.0"), None);
    assert!(!note_stays(&folder));
}
