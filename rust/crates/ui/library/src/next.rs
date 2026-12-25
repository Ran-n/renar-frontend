/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:30.849944
+ Revised: 	2026/12/25 10:20:09.674866
*/

//! Marking the next episode of a series watched without opening it.
//!
//! The episode itself is marked, so the watch gets its place in the history and counts in the stats, and the server alone
//! decides when a series is finished. Only a count kept by hand, which the server's own count doesn't know, finishes a
//! series that has ended here.

use renar_model_api::{Entry, EntryChange, EpisodeSet, RatingsSummary, Status};
use renar_platform_api::{Api, ApiError, EpisodeRef};

use crate::rules::is_over;

/// Marks the next episode of `entry` and answers the entry as it is then.
///
/// # Errors
///
/// What the server answers when it doesn't take the mark, or doesn't give the entry back.
pub async fn mark_next_episode(api: &Api, entry: &Entry) -> Result<Entry, ApiError> {
    let Some((season, episode)) = entry.next_season.zip(entry.next_episode) else {
        return api.change_entry(entry.id, &counted_by_hand(entry)).await;
    };
    let of = EpisodeRef {
        of: entry.id,
        season,
        episode,
    };
    let watched = EpisodeSet {
        watched: Some(true),
        ..EpisodeSet::default()
    };
    let summary = api.set_episode(of, &watched).await?;
    let change = kept_progress(entry, &summary);
    if change == EntryChange::default() {
        api.entry(entry.id).await
    } else {
        api.change_entry(entry.id, &change).await
    }
}

/// Whether a series counted by hand is at its last known episode without being finished: more may come, and marking
/// another one changes nothing.
#[must_use]
pub fn is_caught_up(entry: &Entry) -> bool {
    let unknown_next = entry.next_season.is_none() || entry.next_episode.is_none();
    let at_the_end = total(entry).is_some_and(|total| entry.episodes_watched >= total);
    unknown_next && at_the_end && entry.status != Status::Completed
}

fn total(entry: &Entry) -> Option<i32> {
    entry.total_episodes.filter(|total| *total > 0)
}

/// One more on the counter, up to the total; reaching it finishes a series that has ended.
fn one_more(entry: &Entry) -> EntryChange {
    let watched = entry.episodes_watched + 1;
    let total = total(entry);
    let finishes = total.is_some_and(|total| watched >= total) && is_over(entry);
    EntryChange {
        episodes_watched: Some(Some(total.map_or(watched, |total| watched.min(total)))),
        status: finishes.then_some(Some(Status::Completed)),
        ..EntryChange::default()
    }
}

/// One more on the counter of a series whose episodes aren't known, which it also takes up again.
fn counted_by_hand(entry: &Entry) -> EntryChange {
    let mut change = one_more(entry);
    if matches!(entry.status, Status::WantToWatch | Status::Paused) {
        change.status.get_or_insert(Some(Status::Watching));
    }
    change
}

/// What marking one episode must not lose. The server counts the marked episodes alone, so a count typed by hand would
/// fall to 1; and it leaves a paused series paused.
fn kept_progress(entry: &Entry, summary: &RatingsSummary) -> EntryChange {
    let mut change = if summary.item_episodes_watched < entry.episodes_watched {
        one_more(entry)
    } else {
        EntryChange::default()
    };
    if entry.status == Status::Paused && summary.item_status == Status::Paused {
        change.status.get_or_insert(Some(Status::Watching));
    }
    change
}

#[cfg(test)]
mod tests {
    use renar_model_api::{Entry, EntryChange, RatingsSummary, Status};

    use super::{counted_by_hand, is_caught_up, kept_progress};
    use crate::rows::samples::entry;

    fn show(status: Status, watched: i32, show_status: &str) -> Entry {
        Entry {
            status,
            episodes_watched: watched,
            total_episodes: Some(10),
            show_status: Some(show_status.into()),
            ..entry(1)
        }
    }

    fn change(watched: Option<i32>, status: Option<Status>) -> EntryChange {
        EntryChange {
            episodes_watched: watched.map(Some),
            status: status.map(Some),
            ..EntryChange::default()
        }
    }

    fn summary(watched: i32, status: Status) -> RatingsSummary {
        RatingsSummary {
            overall_rating: None,
            episode_avg: None,
            combined_score: None,
            rated_episodes: 0,
            rewatch_count: 0,
            item_status: status,
            item_episodes_watched: watched,
            item_current_season: None,
            item_current_episode: None,
            season_completed: false,
        }
    }

    #[test]
    fn counting_by_hand_takes_a_series_up_again_and_finishes_one_that_ended() {
        let paused = show(Status::Paused, 3, "Ended");
        assert_eq!(
            counted_by_hand(&paused),
            change(Some(4), Some(Status::Watching))
        );
        let last = show(Status::Paused, 9, "Ended");
        assert_eq!(
            counted_by_hand(&last),
            change(Some(10), Some(Status::Completed))
        );
        let goes_on = show(Status::Watching, 10, "Returning Series");
        assert_eq!(counted_by_hand(&goes_on), change(Some(10), None));
    }

    #[test]
    fn a_count_typed_by_hand_doesn_t_fall_to_the_marked_episodes() {
        let typed = show(Status::Watching, 5, "Returning Series");
        let answer = summary(1, Status::Watching);
        assert_eq!(kept_progress(&typed, &answer), change(Some(6), None));
        let answer = summary(6, Status::Watching);
        assert_eq!(kept_progress(&typed, &answer), EntryChange::default());
    }

    #[test]
    fn a_paused_series_goes_on_when_an_episode_is_marked() {
        let paused = show(Status::Paused, 5, "Returning Series");
        let answer = summary(6, Status::Paused);
        let expected = change(None, Some(Status::Watching));
        assert_eq!(kept_progress(&paused, &answer), expected);
    }

    #[test]
    fn caught_up_is_the_last_known_episode_of_an_unfinished_series() {
        assert!(is_caught_up(&show(
            Status::Watching,
            10,
            "Returning Series"
        )));
        assert!(!is_caught_up(&show(Status::Completed, 10, "Ended")));
        assert!(!is_caught_up(&show(
            Status::Watching,
            9,
            "Returning Series"
        )));
    }
}
