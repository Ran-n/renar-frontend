/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:29.587409
+ Revised: 	2026/12/28 08:39:23.887775
*/

//! Marking the next episode watched, from Home's cards or the library's menu, without opening the show.
//!
//! The episode itself is marked, so the watch gets its place in the history and the numbers, and the server alone
//! decides when a show is finished. Only a count kept by hand, which the server's recount doesn't know, finishes an
//! ended show here.

use renar_model_api::{Entry, EntryChange, EpisodeSet, Kind, RatingsSummary, Status};
use renar_platform_api::{Api, ApiError, EpisodeRef};

use crate::wording::media::has_ended;

/// Marks the next episode of a show, or the film itself, and answers the entry as it now stands.
///
/// # Errors
/// [`ApiError`] as any call; the episode may be marked and only its entry unread.
pub async fn mark_next(api: &Api, entry: &Entry) -> Result<Entry, ApiError> {
    if matches!(entry.media_type, Kind::Film | Kind::Unknown) {
        return api.change_entry(entry.id, &finished()).await;
    }
    let (Some(season), Some(episode)) = (entry.next_season, entry.next_episode) else {
        return api.change_entry(entry.id, &counted_by_hand(entry)).await;
    };
    let of = EpisodeRef {
        of: entry.id,
        season,
        episode,
    };
    let write = EpisodeSet {
        watched: Some(true),
        ..EpisodeSet::default()
    };
    let summary = api.set_episode(of, &write).await?;
    let kept = kept_progress(entry, &summary);
    if kept == EntryChange::default() {
        api.entry(entry.id).await
    } else {
        api.change_entry(entry.id, &kept).await
    }
}

/// The change that finishes a film or a book.
#[must_use]
pub fn finished() -> EntryChange {
    EntryChange {
        status: Some(Some(Status::Completed)),
        ..EntryChange::default()
    }
}

/// Whether a show counted by hand stands at its last known episode without being finished: more may come, and marking
/// another one changes nothing.
#[must_use]
pub fn is_caught_up(entry: &Entry) -> bool {
    let next_unknown = entry.next_season.is_none() || entry.next_episode.is_none();
    let total = entry.total_episodes.filter(|&total| total > 0);
    let at_the_end = total.is_some_and(|total| entry.episodes_watched >= total);
    next_unknown && at_the_end && entry.status != Status::Completed
}

/// The count raised by one, up to the total; reaching it finishes a show that has ended.
fn one_more(entry: &Entry) -> EntryChange {
    let watched = entry.episodes_watched + 1;
    let total = entry.total_episodes.filter(|&total| total > 0);
    let whole = total.is_some_and(|total| watched >= total);
    let ended = entry.show_status.as_deref().is_some_and(has_ended);
    EntryChange {
        episodes_watched: Some(Some(watched.min(total.unwrap_or(watched)))),
        status: (whole && ended).then_some(Some(Status::Completed)),
        ..EntryChange::default()
    }
}

/// One more on the count, for a show whose episodes aren't known.
fn counted_by_hand(entry: &Entry) -> EntryChange {
    let mut change = one_more(entry);
    if matches!(entry.status, Status::WantToWatch | Status::Paused) {
        change.status.get_or_insert(Some(Status::Watching));
    }
    change
}

/// What marking one episode must not lose. The server recounts from the marked episodes alone, so a count typed in by
/// hand would fall to 1; and it leaves a paused show paused.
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
    use std::sync::atomic::{AtomicUsize, Ordering};

    use dioxus::prelude::*;
    use renar_model_api::{Entry, EntryChange, RatingsSummary, Status};
    use renar_platform_api::Api;
    use renar_ui_shared::testing::{live, serve, settle, use_app_on};
    use renar_ui_shared::{Change, use_changes, write_entry, written};
    use serde_json::json;

    use super::{counted_by_hand, is_caught_up, kept_progress, mark_next};
    use crate::testing::entry;

    fn summary(status: &str, watched: i32) -> RatingsSummary {
        serde_json::from_value(json!({
            "rated_episodes": 0, "rewatch_count": 0, "item_status": status, "item_episodes_watched": watched
        }))
        .expect("a summary")
    }

    fn change(watched: Option<i32>, status: Option<Status>) -> EntryChange {
        EntryChange {
            episodes_watched: watched.map(Some),
            status: status.map(Some),
            ..EntryChange::default()
        }
    }

    #[test]
    fn a_count_by_hand_stops_at_the_total_and_finishes_only_an_ended_show() {
        let at = |watched, show| {
            let fields =
                json!({"episodes_watched": watched, "total_episodes": 10, "show_status": show});
            counted_by_hand(&entry(&fields))
        };
        assert_eq!(at(3, "Ended"), change(Some(4), None));
        assert_eq!(at(9, "Ended"), change(Some(10), Some(Status::Completed)));
        assert_eq!(at(9, "Canceled"), change(Some(10), Some(Status::Completed)));
        assert_eq!(at(10, "Returning Series"), change(Some(10), None));
    }

    #[test]
    fn a_count_by_hand_takes_a_paused_or_planned_show_up_again() {
        for status in ["paused", "want_to_watch"] {
            let counted = counted_by_hand(&entry(&json!({"status": status})));
            assert_eq!(counted, change(Some(1), Some(Status::Watching)));
        }
    }

    #[test]
    fn marking_an_episode_keeps_a_higher_count_and_wakes_a_paused_show() {
        let kept = |fields, summary| kept_progress(&entry(&fields), &summary);
        let watching = json!({"episodes_watched": 5});
        assert_eq!(
            kept(watching.clone(), summary("watching", 6)),
            EntryChange::default()
        );
        assert_eq!(
            kept(watching, summary("watching", 1)),
            change(Some(6), None)
        );
        let paused = json!({"status": "paused"});
        assert_eq!(
            kept(paused.clone(), summary("paused", 1)),
            change(None, Some(Status::Watching))
        );
        assert_eq!(
            kept(paused, summary("completed", 1)),
            EntryChange::default()
        );
    }

    #[component]
    fn App(server: String) -> Element {
        use_app_on(&server);
        let mut told = use_context_provider(|| Signal::new(Vec::new()));
        use_context_provider(|| Signal::new(None::<bool>));
        use_changes(move |change| told.write().push(change));
        rsx! {}
    }

    /// Marks the third episode of a series whose entry the server then answers with each status of `reads`, one a time.
    /// Whether the reader was told it was done, and what the screens were.
    async fn mark(reads: &'static [u16]) -> (bool, Vec<Change>) {
        let asked = AtomicUsize::new(0);
        let server = serve(move |request| {
            if request == "PUT /media/1/episodes/1/3" {
                let summary = serde_json::to_string(&summary("watching", 3));
                return (200, summary.expect("written"));
            }
            assert_eq!(request, "GET /media/1");
            let at = asked.fetch_add(1, Ordering::SeqCst);
            let read = serde_json::to_string(&show(3));
            (reads[at], read.expect("written"))
        });
        let mut dom = VirtualDom::new_with_props(App, AppProps { server });
        dom.rebuild_in_place();
        dom.in_scope(ScopeId::APP, || {
            let api = consume_context::<Api>();
            let marking = async move { mark_next(&api, &show(2)).await };
            let marking = write_entry(1, marking, |marked| Some(marked));
            spawn(async move {
                let is_done = marking.await.is_ok();
                written(1).await; // the screens have been told by then
                consume_context::<Signal<Option<bool>>>().set(Some(is_done));
            });
        });
        let is_done = |dom: &VirtualDom| {
            dom.in_scope(ScopeId::APP, || {
                *consume_context::<Signal<Option<bool>>>().peek()
            })
        };
        live(&mut dom, |dom| is_done(dom).is_some()).await;
        settle(&mut dom);
        let told = dom.in_scope(ScopeId::APP, || {
            consume_context::<Signal<Vec<Change>>>().peek().clone()
        });
        (is_done(&dom) == Some(true), told)
    }

    /// A series with `watched` episodes of its first season.
    fn show(watched: i32) -> Entry {
        let next = watched + 1;
        entry(&json!({"episodes_watched": watched, "next_season": 1, "next_episode": next}))
    }

    /// Home went on offering the episode that was marked already.
    #[tokio::test]
    async fn an_episode_that_is_marked_is_told_when_its_entry_can_t_be_read_at_first() {
        let read = || vec![Change::Entry(Box::new(show(3)))];
        assert_eq!(mark(&[200]).await, (true, read()));
        assert_eq!(mark(&[500, 200]).await, (false, read()));
        assert_eq!(
            mark(&[404]).await,
            (false, vec![]),
            "it is gone: nothing more is asked"
        );
    }

    #[test]
    fn only_a_show_at_its_last_known_episode_is_caught_up() {
        let end = json!({"episodes_watched": 10, "total_episodes": 10});
        assert!(is_caught_up(&entry(&end)));
        let mut finished = end.clone();
        finished["status"] = json!("completed");
        assert!(!is_caught_up(&entry(&finished)));
        let mut goes_on = end;
        goes_on["next_season"] = json!(2);
        goes_on["next_episode"] = json!(1);
        assert!(!is_caught_up(&entry(&goes_on)));
        assert!(!is_caught_up(&entry(&json!({"episodes_watched": 3}))));
    }
}
