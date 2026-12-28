/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:31.132942
+ Revised: 	2026/12/28 06:59:47.321969
*/

//! What the menu of a title may do: the statuses it can go to, and what asks before it is done.

use renar_model_api::{Entry, Kind, Status};
use renar_ui_home::wording::media;

/// The statuses the menu offers. Nothing leaves a finished or a dropped title from here.
pub fn next_statuses(entry: &Entry) -> Vec<Status> {
    let next = media::next_statuses(entry.status);
    media::allowed(entry.media_type, entry.show_status.as_deref(), next)
}

/// Whether the menu offers to mark the next episode.
pub fn has_a_next_episode(entry: &Entry) -> bool {
    entry.media_type == Kind::TvShow && !matches!(entry.status, Status::Completed | Status::Dropped)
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

    use super::{has_a_next_episode, is_web_link, next_statuses};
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
