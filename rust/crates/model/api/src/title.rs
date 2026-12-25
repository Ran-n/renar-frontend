/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:12.849479
+ Revised: 	2026/12/25 01:41:25.870618
*/

//! What the reader has watched of a title.

use crate::{Episode, Watched};

impl Watched {
    /// Whether the reader has watched `episode`.
    #[must_use]
    pub fn has(&self, episode: &Episode) -> bool {
        self.watched
            .iter()
            .any(|seen| seen.season == episode.season && seen.episode == episode.episode)
    }
}

#[cfg(test)]
mod tests {
    use crate::{Entry, EntryChange, Episode, Watched};

    #[test]
    fn an_episode_is_watched_by_season_and_number() {
        let seen: Watched = serde_json::from_value(serde_json::json!({
            "rated_episodes": 0, "rewatch_count": 0, "item_status": "watching", "item_episodes_watched": 1,
            "watched": [{"season": 1, "episode": 2, "rewatch_count": 0}]
        }))
        .expect("an episode list");
        let at = |season, episode| Episode {
            season,
            episode,
            ..Episode::default()
        };
        assert!(seen.has(&at(1, 2)));
        assert!(!seen.has(&at(2, 2)));
    }

    #[test]
    fn a_change_tells_a_cleared_field_from_one_left_alone() {
        let change = EntryChange {
            rating: Some(None),
            notes: Some(Some("Good".into())),
            ..EntryChange::default()
        };
        let sent = serde_json::json!({"rating": null, "notes": "Good"});
        assert_eq!(serde_json::to_value(&change).expect("a body"), sent);
        let read: EntryChange = serde_json::from_value(sent).expect("the same change");
        assert_eq!(read, change);
    }

    #[test]
    fn a_missing_field_the_server_always_sends_is_an_error() {
        assert!(serde_json::from_str::<Entry>(r#"{"id": 1}"#).is_err());
    }
}
