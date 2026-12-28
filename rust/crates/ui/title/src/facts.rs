/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.468722
+ Revised: 	2026/12/28 05:36:15.444973
*/

//! What a title is, in words.

use jiff::civil::Date;
use renar_model_api::{Details, Entry, Kind, Progress, Seen, Standing, Status};
use renar_model_i18n::{Lang, fill};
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
    let own = now.filter(|now| *now == Status::Unknown);
    let allowed = all.into_iter().chain(own).filter(|status| match status {
        Status::Completed => !airing || now == Some(Status::Completed),
        Status::Dropped => now.is_some(), // nobody adds what they dropped
        _ => true,
    });
    allowed.collect()
}

/// The status a title is added with once `picked` was chosen: one that is no longer offered gives way to the first.
pub fn startable(kind: Kind, state: Option<&str>, picked: Status) -> Status {
    if statuses(kind, state, None).contains(&picked) {
        picked
    } else {
        Status::WantToWatch
    }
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
    let text = if matches!(kind, Kind::Film | Kind::Unknown) {
        words.tr("{n} min")
    } else {
        words.tr("~{n} min/ep")
    };
    Some(fill(text, &[("n", &minutes)]))
}

/// The bar of a series: the share seen of the episodes that have aired. A finished one is full, as in the library,
/// also when no episode is marked.
pub fn progress(entry: &Entry) -> Option<Progress> {
    let episodes = entry
        .episodes()
        .filter(|_| entry.media_type == Kind::TvShow)?;
    let is_finished = entry.status == Status::Completed;
    Some(Progress {
        share: if is_finished { 1.0 } else { episodes.share() },
        standing: entry.standing(),
    })
}

/// How far a series is, in words: "9/12 episodes · 75% · 2 to air". Without the count of those that have aired,
/// all that were announced count.
pub fn progress_text(entry: &Entry, lang: Lang) -> Option<String> {
    if entry.media_type != Kind::TvShow {
        return None;
    }
    let seen = entry.episodes().map(|episodes| seen_text(episodes, lang));
    let up_to_date = (entry.standing() == Standing::UpToDate).then(|| lang.tr("Up to date"));
    let to_air = to_air(entry).map(|count| match count {
        1 => lang.tr("1 to air").to_owned(),
        many => fill(lang.tr("{n} to air"), &[("n", &many.to_string())]),
    });
    let parts = [seen, up_to_date.map(str::to_owned), to_air];
    let parts: Vec<_> = parts.into_iter().flatten().collect();
    (!parts.is_empty()).then(|| parts.join(" · "))
}

fn seen_text(episodes: Seen, lang: Lang) -> String {
    let text = if episodes.of == 1 {
        lang.tr("{eps}/{total} episode · {pct}%")
    } else {
        lang.tr("{eps}/{total} episodes · {pct}%")
    };
    let (seen, of) = (episodes.seen.to_string(), episodes.of.to_string());
    let percent = format!("{:.0}", episodes.share() * 100.0);
    fill(
        text,
        &[
            ("eps", seen.as_str()),
            ("total", of.as_str()),
            ("pct", percent.as_str()),
        ],
    )
}

/// How many announced episodes are to come; `None` for none, for a series that has ended, whatever its numbers say, and
/// when nobody knows which have aired.
fn to_air(entry: &Entry) -> Option<i32> {
    let ended = entry
        .show_status
        .as_deref()
        .is_some_and(|state| ENDED.contains(&state));
    let count = entry.total_episodes? - entry.episodes_aired?;
    (count > 0 && !ended).then_some(count)
}

/// Whether the reader has every episode there is to watch marked; `None` when there is none.
pub fn is_all_marked(entry: &Entry) -> Option<bool> {
    let episodes = entry.episodes()?;
    // a finished series has nothing left to see, however few of its episodes are marked
    let is_all = if entry.status == Status::Completed {
        entry.episodes_watched >= episodes.of
    } else {
        episodes.is_all()
    };
    Some(is_all && entry.episodes_watched > 0)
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
    use renar_model_api::{Entry, Kind, Standing, Status};
    use renar_model_i18n::Lang;
    use serde_json::{Value, from_value, json};

    use super::{is_all_marked, is_web, progress, progress_text, startable, statuses};

    /// A series with 12 episodes aired of 14, with `fields` laid over it.
    fn series(fields: Value) -> Entry {
        let mut whole = json!({
            "id": 1, "media_type": "tv_show", "title_id": 2, "title": "Low Tide", "display_title": "Low Tide",
            "status": "watching", "show_status": "Returning Series", "total_episodes": 14, "episodes_watched": 9,
            "episodes_aired": 12, "episodes_left": 3, "is_favorite": false,
            "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z"
        });
        let Value::Object(fields) = fields else {
            panic!("an object")
        };
        whole.as_object_mut().expect("an object").extend(fields);
        from_value(whole).expect("a library entry")
    }

    #[test]
    fn a_title_is_never_added_with_a_status_no_longer_offered() {
        let after = |state, picked| startable(Kind::TvShow, state, picked);
        let going_on = Some("Returning Series");
        assert_eq!(after(None, Status::Completed), Status::Completed);
        assert_eq!(after(going_on, Status::Completed), Status::WantToWatch);
        assert_eq!(after(going_on, Status::Paused), Status::Paused);
    }

    fn said(fields: Value) -> Option<String> {
        progress_text(&series(fields), Lang::English)
    }

    #[test]
    fn the_line_counts_what_has_aired_and_says_what_is_to_come() {
        let line = |text: &str| Some(text.to_owned());
        assert_eq!(said(json!({})), line("9/12 episodes · 75% · 2 to air"));
        assert_eq!(
            said(json!({"episodes_left": 0})),
            line("12/12 episodes · 100% · Up to date · 2 to air")
        );
        let ended = json!({"episodes_left": 0, "status": "completed", "show_status": "Ended"});
        assert_eq!(said(ended), line("12/12 episodes · 100%"));
        let announced = json!({"episodes_watched": 0, "episodes_aired": 0, "episodes_left": 0});
        assert_eq!(said(announced), line("14 to air"));
        assert_eq!(
            said(json!({"total_episodes": 13})),
            line("9/12 episodes · 75% · 1 to air")
        );
        assert_eq!(said(json!({"media_type": "film"})), None);
    }

    #[test]
    fn without_the_aired_count_the_line_is_as_it_was() {
        let old = json!({"episodes_aired": null, "episodes_left": null});
        assert_eq!(said(old).as_deref(), Some("9/14 episodes · 64%"));
    }

    #[test]
    fn the_bar_is_full_and_up_to_date_with_every_aired_episode_seen() {
        let bar = progress(&series(json!({"episodes_left": 0}))).expect("a bar");
        assert!((bar.share - 1.0).abs() < f64::EPSILON);
        assert_eq!(bar.standing, Standing::UpToDate);
    }

    #[test]
    fn the_bar_of_a_finished_series_is_full_whatever_is_marked() {
        let old = json!({"status": "completed", "episodes_watched": 0, "episodes_aired": null, "episodes_left": null});
        let bar = progress(&series(old)).expect("a bar");
        assert!((bar.share - 1.0).abs() < f64::EPSILON);
        assert_eq!(bar.standing, Standing::At(Status::Completed));
    }

    #[test]
    fn a_show_is_all_marked_without_waiting_for_what_is_to_air() {
        assert_eq!(is_all_marked(&series(json!({}))), Some(false));
        let seen = json!({"episodes_watched": 12, "episodes_left": 0});
        assert_eq!(is_all_marked(&series(seen)), Some(true));
        for (marked, all) in [(0, false), (3, false), (12, true), (13, true)] {
            let done =
                json!({"status": "completed", "episodes_watched": marked, "episodes_left": 0});
            assert_eq!(is_all_marked(&series(done)), Some(all), "{marked}");
        }
    }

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
        let newer = Status::Unknown;
        assert!(statuses(Kind::Film, None, Some(newer)).contains(&newer));
        assert!(!statuses(Kind::Film, None, Some(Status::Paused)).contains(&newer));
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
