/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:31.132942
+ Revised: 	2026/12/25 02:50:31.132942
*/

//! What the menu of a title may do: the statuses it can go to, and what asks before it is done.

use renar_model_api::{Entry, Kind, Status};

/// The catalog's words for a series that gets no more episodes.
const OVER: [&str; 2] = ["Ended", "Canceled"];

/// Whether a series gets no more episodes, as far as the catalog knows.
pub fn is_over(entry: &Entry) -> bool {
    let status = entry.show_status.as_deref();
    status.is_some_and(|status| OVER.contains(&status))
}

/// Whether more episodes are to come. Such a series is never finished.
fn goes_on(entry: &Entry) -> bool {
    let known = entry.show_status.as_deref().is_some_and(|s| !s.is_empty());
    entry.media_type == Kind::TvShow && known && !is_over(entry)
}

/// The statuses the menu offers. Nothing leaves a finished or a dropped title from here.
pub fn next_statuses(entry: &Entry) -> Vec<Status> {
    let next: &[Status] = match entry.status {
        Status::WantToWatch => &[Status::Watching, Status::Dropped],
        Status::Watching => &[Status::Paused, Status::Completed, Status::Dropped],
        Status::Paused => &[Status::Completed, Status::Dropped],
        Status::Completed | Status::Dropped => &[],
    };
    let offered = |status: &Status| *status != Status::Completed || !goes_on(entry);
    next.iter().copied().filter(offered).collect()
}

/// Whether the menu offers to mark the next episode.
pub fn has_a_next_episode(entry: &Entry) -> bool {
    entry.media_type == Kind::TvShow && !matches!(entry.status, Status::Completed | Status::Dropped)
}

/// Whether removing it loses something the reader noted: a rating, progress, or having begun it.
pub fn has_notes(entry: &Entry) -> bool {
    entry.rating.is_some_and(|rating| rating != 0)
        || entry.episodes_watched != 0
        || entry.status != Status::WantToWatch
}

/// Whether `url` may be opened: only a web address with a host. A reader's own link must never reach the system as a
/// file, a script or another app's link.
pub fn is_web_link(url: &str) -> bool {
    if url.chars().any(|c| c <= ' ' || c == '\u{7f}') {
        return false;
    }
    let Some((scheme, rest)) = url.split_once("://") else {
        return false;
    };
    let host = rest.split(['/', '?', '#']).next().unwrap_or_default();
    let is_web = ["http", "https"]
        .iter()
        .any(|web| scheme.eq_ignore_ascii_case(web));
    is_web && !host.is_empty()
}

#[cfg(test)]
mod tests {
    use renar_model_api::{Entry, Status};

    use super::{has_a_next_episode, has_notes, is_web_link, next_statuses};
    use crate::rows::samples::entry;

    #[test]
    fn a_series_that_goes_on_is_never_offered_as_finished() {
        let offered = |status: &str| {
            next_statuses(&Entry {
                show_status: Some(status.into()),
                ..entry(1)
            })
        };
        assert_eq!(
            offered("Returning Series"),
            [Status::Paused, Status::Dropped]
        );
        let all = [Status::Paused, Status::Completed, Status::Dropped];
        assert_eq!(offered("Ended"), all);
        assert_eq!(offered(""), all, "nothing says that it goes on");
    }

    #[test]
    fn a_dropped_title_goes_nowhere_from_the_menu() {
        let dropped = Entry {
            status: Status::Dropped,
            ..entry(1)
        };
        assert!(next_statuses(&dropped).is_empty() && !has_a_next_episode(&dropped));
        assert!(has_a_next_episode(&entry(1)));
    }

    #[test]
    fn only_a_planned_title_without_a_rating_loses_nothing() {
        let planned = Entry {
            status: Status::WantToWatch,
            ..entry(1)
        };
        assert!(!has_notes(&planned));
        assert!(has_notes(&entry(1)));
        assert!(has_notes(&Entry {
            rating: Some(80),
            ..planned
        }));
    }

    #[test]
    fn only_web_addresses_open() {
        for url in ["https://example.org/a?b#c", "HTTP://example.org"] {
            assert!(is_web_link(url), "{url}");
        }
        for url in [
            "file:///etc/hosts",
            "javascript:alert(1)",
            "https://",
            "https:///path",
            "https://a b",
            "example.org",
            "",
        ] {
            assert!(!is_web_link(url), "{url}");
        }
    }
}
