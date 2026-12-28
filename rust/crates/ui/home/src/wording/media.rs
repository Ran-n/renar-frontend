/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:30.571019
+ Revised: 	2026/12/28 05:36:14.679854
*/

//! The words for statuses, kinds and whether a show goes on.

use renar_model_api::{Entry, Kind, Status, User};

use super::books;

/// Every status, in the order a title's own menu lists them.
pub const STATUSES: [Status; 5] = [
    Status::WantToWatch,
    Status::Watching,
    Status::Paused,
    Status::Completed,
    Status::Dropped,
];

/// The name `entry` goes by: its original one when the reader asked for those and it has one.
#[must_use]
pub fn shown_title<'a>(entry: &'a Entry, user: Option<&User>) -> &'a str {
    let original = entry.original_title.as_deref();
    let original = original.filter(|title| !title.is_empty());
    match original {
        Some(title) if user.is_some_and(|user| user.show_original_titles) => title,
        _ if entry.display_title.is_empty() => &entry.title,
        _ => &entry.display_title,
    }
}

/// What a title page calls the kind, in English, a text to translate.
#[must_use]
pub const fn kind_label(kind: Kind) -> &'static str {
    match kind {
        Kind::Film => "Film",
        Kind::TvShow => "TV Show",
        Kind::Book => "Book",
        Kind::Unknown => "Other",
    }
}

/// `status` in English, a text to translate, in the words of the kind.
#[must_use]
pub const fn status_label(status: Status, kind: Kind) -> &'static str {
    match kind {
        Kind::Book => books::status_label(status),
        Kind::Film | Kind::TvShow | Kind::Unknown => status.label(),
    }
}

/// What somebody does with a title they have at `status` ("Ana is watching…"), in English, a text to translate.
#[must_use]
pub const fn status_verb(status: Status, kind: Kind) -> &'static str {
    if matches!(kind, Kind::Book) {
        return books::status_verb(status);
    }
    match status {
        Status::WantToWatch => "wants to watch",
        Status::Watching => "is watching",
        Status::Paused => "paused",
        Status::Completed => "finished",
        Status::Dropped => "dropped",
        Status::Unknown => status.label(),
    }
}

/// Where a title can go from `status`; nowhere once finished or dropped.
#[must_use]
pub const fn next_statuses(status: Status) -> &'static [Status] {
    match status {
        Status::WantToWatch => &[Status::Watching, Status::Dropped],
        Status::Watching => &[Status::Paused, Status::Completed, Status::Dropped],
        Status::Paused => &[Status::Completed, Status::Dropped],
        Status::Completed | Status::Dropped | Status::Unknown => &[],
    }
}

/// Whether a show with the catalog's `show_status` will have no new episodes.
#[must_use]
pub fn has_ended(show_status: &str) -> bool {
    matches!(show_status, "Ended" | "Canceled")
}

/// Whether it is a show known to go on. The server keeps such a one "In progress" once caught up, so "Finished" isn't
/// offered for it; a show whose status isn't known counts as over, and keeps the choice.
#[must_use]
pub fn is_airing(kind: Kind, show_status: Option<&str>) -> bool {
    let known = show_status.filter(|status| !status.is_empty());
    kind == Kind::TvShow && known.is_some_and(|status| !has_ended(status))
}

/// Those of `statuses` that a title can take.
#[must_use]
pub fn allowed(kind: Kind, show_status: Option<&str>, statuses: &[Status]) -> Vec<Status> {
    let airing = is_airing(kind, show_status);
    let statuses = statuses.iter().copied();
    statuses
        .filter(|&status| !airing || status != Status::Completed)
        .collect()
}

/// The catalog's production status in English, a text to translate; one nobody knows stays as it came.
#[must_use]
pub fn show_status_label(show_status: &str) -> &str {
    match show_status {
        "Returning Series" => "Airing",
        "In Production" | "Planned" | "Pilot" => "In production",
        other => other,
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::{Kind, Status, User};
    use renar_model_i18n::Lang;
    use serde_json::json;

    use super::*;
    use crate::testing::entry;

    #[test]
    fn the_original_name_shows_only_when_asked_for_and_known() {
        let user = |show_original_titles| User {
            show_original_titles,
            ..User::default()
        };
        let named = entry(&json!({"display_title": "Meridiano", "original_title": "Midwinter"}));
        assert_eq!(shown_title(&named, Some(&user(true))), "Midwinter");
        assert_eq!(shown_title(&named, Some(&user(false))), "Meridiano");
        assert_eq!(shown_title(&named, None), "Meridiano");
        let plain = entry(&json!({"display_title": "", "original_title": ""}));
        assert_eq!(shown_title(&plain, Some(&user(true))), "Winter Meridian");
    }

    #[test]
    fn a_show_that_goes_on_cant_be_finished() {
        let airing = allowed(Kind::TvShow, Some("Returning Series"), &STATUSES);
        assert!(!airing.contains(&Status::Completed) && airing.len() == 4);
        for (kind, show) in [
            (Kind::TvShow, Some("Ended")),
            (Kind::TvShow, None),
            (Kind::TvShow, Some("")),
            (Kind::Film, Some("Returning Series")),
        ] {
            assert_eq!(allowed(kind, show, &STATUSES).len(), 5, "{kind:?} {show:?}");
        }
    }

    #[test]
    fn every_word_has_its_translations() {
        let known = |text: &str| {
            let mut texts = Lang::Galician.table().iter();
            assert!(texts.any(|(english, _)| *english == text), "{text}");
        };
        for kind in Kind::ALL {
            known(kind_label(kind));
            for status in STATUSES {
                known(status_label(status, kind));
                known(status_verb(status, kind));
            }
        }
        for show in ["Returning Series", "Ended", "Canceled", "Pilot"] {
            known(show_status_label(show));
        }
        assert_eq!(show_status_label("Rumoured"), "Rumoured");
    }
}
