/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:29.188076
+ Revised: 	2026/12/28 09:31:14.298987
*/

//! What the version row and the banner say.

use renar_platform_update::Offer;

use super::*;

const ENGLISH: Lang = Lang::English;

fn offer(version: &str) -> Offer {
    Offer {
        version: version.into(),
        file: format!("renar-{version}-arm64-v8a.apk"),
        size: Some(1),
        sha256: None,
        blake3: String::new(),
        signature: String::new(),
        address: "/app-releases/7/download".into(),
        notes: None,
    }
}

fn snapshot(state: State, version: Option<&str>) -> Snapshot {
    Snapshot {
        state,
        current: "0.30.0".into(),
        offer: version.map(offer),
        newest: version.map(str::to_owned),
        ..Snapshot::default()
    }
}

const LABEL: &str = "0.30.0 · build 5000 · Sideloaded APK";

#[test]
fn the_version_row_names_the_version_the_build_and_the_channel() {
    let stamp = Stamp {
        version: "0.30.0",
        number: Some(5000),
        commit: "1a2b3c4",
        channel: "apk",
    };
    assert_eq!(
        version_label(stamp, ENGLISH),
        "0.30.0 · build 5000 (1a2b3c4) · Sideloaded APK"
    );
    let unstamped = Stamp {
        number: None,
        commit: "unknown",
        channel: "source",
        ..stamp
    };
    assert_eq!(
        version_label(unstamped, ENGLISH),
        "0.30.0 · build unknown · Built from source"
    );
    assert_eq!(build_text(Some(5000), "unknown"), "5000");
}

#[test]
fn a_channel_without_a_name_of_its_own_is_shown_capitalised() {
    assert_eq!(channel_label("aab", ENGLISH), "Google Play");
    assert_eq!(channel_label("web", ENGLISH), "Web");
    assert_eq!(channel_label(" unknown ", ENGLISH), "Unknown");
    assert_eq!(channel_label("", ENGLISH), "Unknown");
    assert_eq!(channel_label("setup", ENGLISH), "Setup");
}

#[test]
fn the_phones_row_follows_the_update() {
    let line = |snapshot: &Snapshot| phone_line(LABEL, snapshot, ENGLISH);
    assert_eq!(line(&snapshot(State::Idle, None)), LABEL);
    assert_eq!(
        line(&snapshot(State::Available, Some("0.31.0"))),
        "0.30.0 · 0.31.0 available"
    );
    let downloading = Snapshot {
        percent: 42,
        ..snapshot(State::Downloading, Some("0.31.0"))
    };
    assert_eq!(line(&downloading), "Downloading… 42%");
    let ready = line(&snapshot(State::Ready, Some("0.31.0")));
    assert!(ready.starts_with("Checked and ready."), "{ready}");
}

#[test]
fn a_notice_stands_under_the_label_only_while_nothing_is_offered() {
    let failed = Snapshot {
        notice: Some(Notice::CheckFailed),
        ..snapshot(State::Idle, None)
    };
    let expected = format!("{LABEL}\nCouldn't check for updates. Try again later.");
    assert_eq!(phone_line(LABEL, &failed, ENGLISH), expected);
    let known = Snapshot {
        notice: Some(Notice::CheckFailed),
        ..snapshot(State::Available, Some("0.31.0"))
    };
    assert_eq!(
        phone_line(LABEL, &known, ENGLISH),
        "0.30.0 · 0.31.0 available"
    );
}

#[test]
fn every_failed_download_has_its_own_words_and_a_cancelled_one_none() {
    assert_eq!(failure_text(Outcome::Ok, ENGLISH), None);
    assert_eq!(failure_text(Outcome::Cancelled, ENGLISH), None);
    let failures = [
        Outcome::Damaged,
        Outcome::Unsigned,
        Outcome::Failed,
        Outcome::TimedOut,
        Outcome::TooLarge,
        Outcome::NotHttps,
    ];
    let mut texts: Vec<_> = failures
        .iter()
        .filter_map(|outcome| failure_text(*outcome, ENGLISH))
        .collect();
    texts.dedup();
    assert_eq!(texts.len(), failures.len());
}

#[test]
fn the_installers_answer_is_told_only_when_the_reader_must_act() {
    assert_eq!(handed_text(&Handed::Started, ENGLISH), None);
    assert_eq!(handed_text(&Handed::Closing, ENGLISH), None);
    let refused = handed_text(&Handed::Declined, ENGLISH).expect("told");
    assert!(refused.1);
    let busy = handed_text(&Handed::Busy, ENGLISH).expect("told");
    assert!(!busy.1);
    let gone = handed_text(&Handed::Gone, ENGLISH).expect("told");
    assert!(gone.0.ends_with("Tap Update first.") && gone.1);
    let permission = handed_text(&Handed::NeedsPermission, ENGLISH).expect("told");
    assert!(!permission.1);
    assert_eq!(
        handed_text(&Handed::Error("why".into()), ENGLISH),
        Some(("Couldn't start the installer.", true))
    );
    assert!(
        setup_failed_text(ENGLISH).ends_with("https://github.com/Ran-n/renar-frontend/releases.")
    );
}

#[test]
fn a_setup_that_stopped_is_told_in_every_language() {
    assert_eq!(
        stopped_title("0.31.0", ENGLISH),
        "Renar 0.31.0 was not installed"
    );
    for lang in Lang::ALL.into_iter().filter(|lang| *lang != ENGLISH) {
        assert!(stopped_title("0.31.0", lang).contains("0.31.0"));
        assert_ne!(
            stopped_title("0.31.0", lang),
            stopped_title("0.31.0", ENGLISH)
        );
        assert_ne!(stopped_text(lang), stopped_text(ENGLISH));
    }
}

const UNCHECKED: Desk = Desk {
    skipped: None,
    answered: None,
};
const CHECKED: Desk = Desk {
    answered: Some("14:02"),
    ..UNCHECKED
};

fn status(snapshot: &Snapshot, desk: Desk) -> String {
    status_text(snapshot, desk, ENGLISH)
}

#[test]
fn a_computers_status_line_follows_the_last_check() {
    let (none, checked) = (UNCHECKED, CHECKED);
    assert_eq!(
        status(&snapshot(State::Idle, None), none),
        "Not checked yet"
    );
    assert_eq!(
        status(&snapshot(State::Idle, None), checked),
        "Up to date. Checked at 14:02."
    );
    assert_eq!(
        status(&snapshot(State::Available, Some("0.31.0")), checked),
        "Renar 0.31.0 is available"
    );
    let skipped = Desk {
        skipped: Some("0.31.0"),
        ..checked
    };
    assert_eq!(
        status(&snapshot(State::Available, Some("0.31.0")), skipped),
        "Renar 0.31.0 is skipped."
    );
}

#[test]
fn a_computers_status_line_follows_the_download_and_a_missing_build() {
    let checked = CHECKED;
    assert_eq!(
        status(&snapshot(State::Ready, Some("0.31.0")), checked),
        "Ready to install"
    );
    let closing = status(&snapshot(State::Installing, Some("0.31.0")), checked);
    assert_eq!(closing, "Saving and updating…");
    let unbuilt = Snapshot {
        notice: Some(Notice::NoBuild),
        newest: Some("0.31.0".into()),
        ..snapshot(State::Idle, None)
    };
    assert_eq!(
        status(&unbuilt, checked),
        "Renar 0.31.0 has no build for this system yet."
    );
}
