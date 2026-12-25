/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:29.066142
+ Revised: 	2026/12/25 14:19:29.066142
*/

//! When the banner shows, and what it tells.

use super::*;

fn shown(copy: Runs) -> Shown<'static> {
    Shown {
        copy,
        state: State::Available,
        version: Some("0.31.0"),
        announced: false,
        closed: None,
        skipped: None,
    }
}

#[test]
fn a_phones_banner_shows_from_the_starts_check_until_it_is_closed() {
    assert!(!banner_shows(shown(Runs::Phone)));
    assert!(banner_shows(Shown {
        announced: true,
        ..shown(Runs::Phone)
    }));
    let downloading = Shown {
        announced: true,
        state: State::Downloading,
        ..shown(Runs::Phone)
    };
    assert!(banner_shows(downloading));
    assert!(!banner_shows(Shown {
        announced: true,
        version: None,
        ..shown(Runs::Phone)
    }));
}

#[test]
fn a_computers_banner_shows_an_offer_that_is_neither_skipped_nor_closed() {
    assert!(banner_shows(shown(Runs::Computer)));
    assert!(!banner_shows(Shown {
        skipped: Some("0.31.0"),
        ..shown(Runs::Computer)
    }));
    assert!(!banner_shows(Shown {
        closed: Some("0.31.0"),
        ..shown(Runs::Computer)
    }));
    assert!(banner_shows(Shown {
        closed: Some("0.30.5"),
        ..shown(Runs::Computer)
    }));
    assert!(!banner_shows(Shown {
        state: State::Idle,
        ..shown(Runs::Computer)
    }));
}

#[test]
fn a_stopped_setup_is_told_until_an_update_is_under_way() {
    for state in [State::Idle, State::Available] {
        assert!(stopped_shows(Some("0.31.0"), state));
        assert!(!stopped_shows(None, state));
    }
    for state in [State::Downloading, State::Ready, State::Installing] {
        assert!(!stopped_shows(Some("0.31.0"), state));
    }
}

#[test]
fn a_copy_that_does_not_update_itself_never_shows_one() {
    assert!(!banner_shows(Shown {
        announced: true,
        ..shown(Runs::Other)
    }));
}
