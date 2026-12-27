/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:29.066142
+ Revised: 	2026/12/27 23:00:19.451199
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

/// What a phone's closed banner leaves behind, with the session `token`.
fn after_closing(token: Option<&'static str>) -> (Option<String>, Option<String>) {
    fn app() -> Element {
        use_context_provider(Updates::new);
        rsx! {}
    }
    let settings = Settings::default();
    let mut dom = VirtualDom::new(app)
        .with_root_context(settings.clone())
        .with_root_context(Api::at("nowhere", token));
    dom.rebuild_in_place();
    let now = dom.in_scope(ScopeId::APP, || {
        let mut updates = consume_context::<Updates>();
        updates.copy.set(Runs::Phone);
        updates.snapshot.set(Snapshot {
            state: State::Available,
            offer: Some(offer()),
            ..Snapshot::default()
        });
        updates.announced.set(true);
        updates.close();
        assert!(!updates.banner());
        updates.closed.peek().clone()
    });
    (now, settings.get(ANNOUNCED))
}

fn offer() -> renar_platform_update::Offer {
    renar_platform_update::Offer {
        version: "0.33.0".into(),
        file: String::new(),
        size: None,
        sha256: None,
        blake3: String::new(),
        signature: String::new(),
        address: String::new(),
        notes: None,
    }
}

#[test]
fn a_banner_closed_while_signed_out_is_closed_only_for_this_run() {
    let version = || Some("0.33.0".to_owned());
    assert_eq!(after_closing(None), (version(), None));
    assert_eq!(after_closing(Some("token")), (version(), version()));
    let closed = Closed {
        now: version(),
        kept: Some("0.32.0".into()),
    };
    assert!(closed.has("0.33.0") && closed.has("0.32.0") && !closed.has("0.34.0"));
}
