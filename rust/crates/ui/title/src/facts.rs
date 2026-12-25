/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.468722
+ Revised: 	2026/12/25 02:50:46.468722
*/

//! What a title is, in words.

use jiff::civil::Date;
use renar_model_api::{Details, Entry, Kind, Status};
use renar_model_i18n::fill;
use renar_ui_shared::Words;
use renar_ui_watch::{day_text, today};

/// The catalog's words for a series that will have no new episodes.
const ENDED: [&str; 2] = ["Ended", "Canceled"];

/// Whether the catalog says that a series goes on. One it says nothing of doesn't count.
fn is_airing(kind: Kind, state: Option<&str>) -> bool {
    kind == Kind::TvShow && state.is_some_and(|state| !state.is_empty() && !ENDED.contains(&state))
}

/// The statuses a title can be given. A series that goes on is never finished: the server keeps it in progress. The one
/// it has already is always there.
pub fn statuses(kind: Kind, state: Option<&str>, now: Option<Status>) -> Vec<Status> {
    let all = [
        Status::WantToWatch,
        Status::Watching,
        Status::Paused,
        Status::Completed,
        Status::Dropped,
    ];
    let airing = is_airing(kind, state);
    let allowed = all.into_iter().filter(|status| match status {
        Status::Completed => !airing || now == Some(Status::Completed),
        Status::Dropped => now.is_some(), // nobody adds what they dropped
        _ => true,
    });
    allowed.collect()
}

/// Whether a series goes on, in the reader's words, and whether it has ended.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct State {
    pub text: String,
    pub ended: bool,
}

/// What the catalog's word `state` says, with the year the series ended when it is known.
pub fn state_of(state: Option<&str>, last_year: Option<i32>, words: Words) -> Option<State> {
    let state = state.filter(|state| !state.is_empty())?;
    let ended = ENDED.contains(&state);
    let text = match state {
        "Returning Series" => words.tr("Airing"),
        "Ended" => words.tr("Ended"),
        "Canceled" => words.tr("Canceled"),
        "In Production" | "Planned" | "Pilot" => words.tr("In production"),
        // better in the catalog's own word than not at all
        other => other,
    };
    let year = last_year.filter(|_| ended);
    let text = year.map_or_else(|| text.to_owned(), |year| format!("{text} ({year})"));
    Some(State { text, ended })
}

/// "1 season · 8 episodes"; empty for what has none.
pub fn counts(details: Option<&Details>, entry: Option<&Entry>, words: Words) -> String {
    let seasons = details.and_then(|details| details.total_seasons);
    let seasons = seasons
        .or(entry.and_then(|entry| entry.total_seasons))
        .filter(|&count| count > 0);
    let Some(seasons) = seasons else {
        return String::new();
    };
    let episodes = details.and_then(|details| details.total_episodes);
    let episodes = episodes
        .or(entry.and_then(|entry| entry.total_episodes))
        .filter(|&count| count > 0);
    let seasons = match seasons {
        1 => words.tr("1 season").to_owned(),
        many => fill(
            words.tr("{seasons} seasons"),
            &[("seasons", &many.to_string())],
        ),
    };
    let episodes = episodes.map(|count| match count {
        1 => words.tr("1 episode").to_owned(),
        many => fill(words.tr("{n} episodes"), &[("n", &many.to_string())]),
    });
    [Some(seasons), episodes]
        .into_iter()
        .flatten()
        .collect::<Vec<_>>()
        .join(" · ")
}

/// "Upcoming · 05 Jan 2027" for a title that isn't out yet.
pub fn upcoming(details: Option<&Details>, entry: Option<&Entry>, words: Words) -> Option<String> {
    let known = details.and_then(|details| details.release_date.as_deref()?.parse::<Date>().ok());
    let day = known.or(entry.and_then(|entry| entry.release_date))?;
    (day > today()).then(|| format!("{} · {}", words.tr("Upcoming"), day_text(day, words)))
}

/// "148 min", or "~45 min/ep" for a series.
pub fn length(kind: Kind, minutes: Option<i32>, words: Words) -> Option<String> {
    let minutes = minutes.filter(|&minutes| minutes > 0)?.to_string();
    let text = if kind == Kind::Film {
        words.tr("{n} min")
    } else {
        words.tr("~{n} min/ep")
    };
    Some(fill(text, &[("n", &minutes)]))
}

/// How far a series is: the share watched, 0 to 100, and the line that says it.
pub fn progress(entry: &Entry, words: Words) -> Option<(f64, String)> {
    let total = entry
        .total_episodes
        .filter(|&total| total > 0 && entry.media_type == Kind::TvShow)?;
    let share = (f64::from(entry.episodes_watched) / f64::from(total)).min(1.0) * 100.0;
    let text = if total == 1 {
        words.tr("{eps}/{total} episode · {pct}%")
    } else {
        words.tr("{eps}/{total} episodes · {pct}%")
    };
    let (watched, total) = (entry.episodes_watched.to_string(), total.to_string());
    let percent = format!("{share:.0}");
    let values = [
        ("eps", watched.as_str()),
        ("total", total.as_str()),
        ("pct", percent.as_str()),
    ];
    Some((share, fill(text, &values)))
}

/// Whether `url` is a web address: a link somebody gave a title must never reach the system as a file or a script.
pub fn is_web(url: &str) -> bool {
    let clean = !url
        .chars()
        .any(|letter| letter.is_whitespace() || letter.is_control());
    let host = url.split_once("://").filter(|(scheme, _)| {
        scheme.eq_ignore_ascii_case("http") || scheme.eq_ignore_ascii_case("https")
    });
    clean && host.is_some_and(|(_, rest)| !rest.starts_with(['/', '?', '#']) && !rest.is_empty())
}

#[cfg(test)]
mod tests {
    use renar_model_api::{Kind, Status};

    use super::{is_web, statuses};

    #[test]
    fn a_series_that_goes_on_cannot_be_finished() {
        let airing = statuses(
            Kind::TvShow,
            Some("Returning Series"),
            Some(Status::Watching),
        );
        assert!(!airing.contains(&Status::Completed));
        for (kind, state) in [
            (Kind::TvShow, Some("Ended")),
            (Kind::TvShow, None),
            (Kind::Film, Some("Released")),
        ] {
            assert!(
                statuses(kind, state, Some(Status::Watching)).contains(&Status::Completed),
                "{kind:?} {state:?}"
            );
        }
    }

    #[test]
    fn nothing_is_added_as_dropped() {
        assert!(!statuses(Kind::Film, None, None).contains(&Status::Dropped));
        assert!(statuses(Kind::Film, None, Some(Status::Paused)).contains(&Status::Dropped));
    }

    #[test]
    fn only_web_addresses_open() {
        for good in ["https://example.org/a?b=c", "HTTP://example.org"] {
            assert!(is_web(good), "{good}");
        }
        for bad in [
            "file:///etc/passwd",
            "javascript:alert(1)",
            "https://",
            "https:///a",
            "https://a b",
            "example.org",
            "intent://x",
        ] {
            assert!(!is_web(bad), "{bad}");
        }
    }
}
