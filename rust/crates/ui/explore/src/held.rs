/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/26 18:59:30.205245
+ Revised: 	2026/12/26 18:59:30.205245
*/

//! What Explore knows of the titles in the reader's library. No server and no screen here.

use std::collections::HashMap;

use renar_model_api::{Entry, MediaKey, Progress};

/// A title of the library.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Held {
    /// The id of its entry; `None` from a server that doesn't say it, and then it can't be removed from here.
    pub entry: Option<i64>,
    /// Its bar, if it has one.
    pub progress: Option<Progress>,
    /// Whether removing it may lose something the reader put in.
    pub has_marks: bool,
}

impl From<&Entry> for Held {
    fn from(entry: &Entry) -> Self {
        Self {
            entry: Some(entry.id),
            progress: entry.progress(),
            has_marks: entry.has_marks(),
        }
    }
}

impl From<&MediaKey> for Held {
    fn from(key: &MediaKey) -> Self {
        Self {
            entry: key.entry_id,
            progress: key.progress(),
            has_marks: true, // the list doesn't say whether it is graded: better one warning too many
        }
    }
}

/// One change of the library.
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Told {
    /// This title is there now, like this.
    Put(i64, Held),
    /// The entry with this id is gone.
    Gone(i64),
}

/// The library's titles, by their id in the catalog.
#[derive(Debug, Clone, PartialEq, Default)]
pub struct Titles(HashMap<i64, Held>);

impl From<Vec<MediaKey>> for Titles {
    fn from(keys: Vec<MediaKey>) -> Self {
        let titles = keys
            .iter()
            .filter_map(|key| Some((key.title_id?, key.into())));
        Self(titles.collect())
    }
}

impl Titles {
    /// What is known of `title`, if it is in the library.
    pub fn get(&self, title: i64) -> Option<Held> {
        self.0.get(&title).copied()
    }

    /// Whether the title of `entry` is known.
    pub fn has(&self, entry: i64) -> bool {
        self.0.values().any(|held| held.entry == Some(entry))
    }

    /// Takes over a change; whether anything is different after it.
    pub fn take(&mut self, told: &Told) -> bool {
        match *told {
            Told::Put(title, held) => {
                let before = self.0.len();
                // an entry linked to another title leaves the one it had
                self.0.retain(|known, other| {
                    *known == title || other.entry != held.entry || held.entry.is_none()
                });
                let moved = self.0.len() != before;
                self.0.insert(title, held) != Some(held) || moved
            }
            Told::Gone(entry) => {
                let before = self.0.len();
                self.0.retain(|_, held| held.entry != Some(entry));
                self.0.len() != before
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::{Entry, MediaKey, Standing};
    use serde_json::{from_value, json};

    use super::{Held, Titles, Told};

    fn key(title: i64, entry: i64) -> MediaKey {
        let key = json!({
            "media_type": "tv_show", "title_id": title, "title": "Low Tide", "url": null, "entry_id": entry,
            "status": "watching", "episodes_aired": 10, "episodes_left": 5, "pages_read": null, "pages_total": null
        });
        from_value(key).expect("a library key")
    }

    fn entry(id: i64, left: i32) -> Entry {
        let entry = json!({
            "id": id, "media_type": "tv_show", "title_id": 7, "title": "Low Tide", "display_title": "Low Tide",
            "status": "watching", "episodes_watched": 10 - left, "episodes_aired": 10, "episodes_left": left,
            "is_favorite": false, "created_at": "2026-12-24T20:00:00Z", "updated_at": "2026-12-24T20:00:00Z"
        });
        from_value(entry).expect("a library entry")
    }

    #[test]
    fn a_title_of_the_library_has_its_bar_and_the_entry_to_remove() {
        let titles = Titles::from(vec![key(7, 70)]);
        let held = titles.get(7).expect("it is there");
        assert_eq!(held.entry, Some(70));
        let bar = held.progress.expect("a bar");
        assert!((bar.share - 0.5).abs() < f64::EPSILON);
        assert!(titles.has(70) && !titles.has(7));
        assert_eq!(titles.get(8), None);
    }

    #[test]
    fn an_older_server_s_title_is_there_without_a_bar_or_a_way_out() {
        let old = json!({"media_type": "tv_show", "title_id": 7, "title": "Low Tide", "url": null});
        let titles = Titles::from(vec![from_value(old).expect("a library key")]);
        let held = titles.get(7).expect("it is there");
        assert_eq!((held.entry, held.progress), (None, None));
    }

    #[test]
    fn an_episode_watched_elsewhere_moves_the_bar() {
        let mut titles = Titles::from(vec![key(7, 70)]);
        let seen = Held::from(&entry(70, 0));
        assert!(titles.take(&Told::Put(7, seen)));
        let bar = titles.get(7).and_then(|held| held.progress);
        assert_eq!(bar.expect("a bar").standing, Standing::UpToDate);
        assert!(!titles.take(&Told::Put(7, seen)), "nothing new");
    }

    #[test]
    fn a_removed_entry_takes_only_its_own_title_with_it() {
        let mut titles = Titles::from(vec![key(7, 70), key(8, 80)]);
        assert!(titles.take(&Told::Gone(70)));
        assert!(titles.get(7).is_none() && titles.get(8).is_some());
        assert!(!titles.take(&Told::Gone(70)));
    }

    #[test]
    fn an_entry_linked_to_another_title_leaves_the_first() {
        let mut titles = Titles::from(vec![key(7, 70), key(8, 80)]);
        assert!(titles.take(&Told::Put(9, Held::from(&entry(70, 5)))));
        assert!(titles.get(7).is_none() && titles.get(9).is_some() && titles.get(8).is_some());
    }

    #[test]
    fn what_was_told_while_the_list_was_on_its_way_wins_over_it() {
        let mut titles = Titles::from(vec![key(7, 70)]);
        for told in [Told::Put(9, Held::from(&entry(90, 5))), Told::Gone(70)] {
            titles.take(&told);
        }
        assert!(titles.get(7).is_none() && titles.get(9).is_some());
    }
}
