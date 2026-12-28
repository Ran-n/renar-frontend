/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/26 18:59:30.136675
+ Revised: 	2026/12/28 05:36:11.525602
*/

//! How far the reader is in a title, counted the same way on every screen: an episode that hasn't aired isn't one they
//! have yet to see. A server from before these counts is taken at its older ones.

use crate::{Entry, FeedEntry, Kind, MediaKey, Status};

/// Episodes seen, of how many.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Seen {
    /// The ones seen.
    pub seen: i32,
    /// All that count; more than 0.
    pub of: i32,
}

impl Seen {
    /// Of the episodes that have aired: `None` when none has, or when the server doesn't say.
    fn of_aired(aired: Option<i32>, left: Option<i32>) -> Option<Self> {
        let (of, left) = (aired.filter(|&aired| aired > 0)?, left?);
        let seen = (of - left).clamp(0, of);
        Some(Self { seen, of })
    }

    /// The share seen, 0 to 1.
    #[must_use]
    pub fn share(self) -> f64 {
        (f64::from(self.seen) / f64::from(self.of)).min(1.0)
    }

    /// Whether nothing is left to see for now.
    #[must_use]
    pub const fn is_all(self) -> bool {
        self.seen >= self.of
    }
}

/// Where the reader is with a title, as its bar says it.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Standing {
    /// They are in the middle of it and have seen every episode that has aired. Its status doesn't change: more may come.
    /// A series they paused or dropped stays that.
    UpToDate,
    /// What its status says.
    At(Status),
}

impl Standing {
    /// The status whose colour its bar has.
    #[must_use]
    pub const fn painted_as(self) -> Status {
        match self {
            Self::UpToDate => Status::Completed,
            Self::At(status) => status,
        }
    }
}

/// A title's bar.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Progress {
    /// How much of it is full, 0 to 1.
    pub share: f64,
    /// What its colour stands for.
    pub standing: Standing,
}

/// What a bar is made from.
struct Facts {
    kind: Kind,
    status: Status,
    /// The episodes that have aired.
    aired: Option<Seen>,
    /// The episodes that count: those, or all that were announced when nobody knows which have aired.
    episodes: Option<Seen>,
    /// The page the reader is at, and the last one.
    pages: (i32, Option<i32>),
}

impl Facts {
    fn standing(&self) -> Standing {
        let has_seen_all = self.aired.is_some_and(Seen::is_all);
        if has_seen_all && self.status == Status::Watching {
            Standing::UpToDate
        } else {
            Standing::At(self.status)
        }
    }

    /// A film has no bar until it is finished, nor has a series before it is begun.
    fn bar(&self) -> Option<Progress> {
        let share = match (self.kind, self.status) {
            (_, Status::Completed) => 1.0,
            (Kind::Film | Kind::Unknown, _) | (Kind::TvShow, Status::WantToWatch) => return None,
            (Kind::TvShow, _) => self.episodes?.share(),
            (Kind::Book, _) => {
                let (read, last) = self.pages;
                (f64::from(read) / f64::from(last.filter(|&last| last > 0)?)).min(1.0)
            }
        };
        let standing = self.standing();
        Some(Progress { share, standing })
    }
}

impl Entry {
    /// The episodes seen of those that have aired; `None` when none has, or when the server doesn't say.
    #[must_use]
    pub fn aired(&self) -> Option<Seen> {
        Seen::of_aired(self.episodes_aired, self.episodes_left)
    }

    /// The episodes seen of those that count: the aired ones, or all that were announced when the server doesn't say
    /// which have aired.
    #[must_use]
    pub fn episodes(&self) -> Option<Seen> {
        if self.episodes_aired.is_some() && self.episodes_left.is_some() {
            return self.aired();
        }
        let of = self.total_episodes.filter(|&total| total > 0)?;
        let seen = self.episodes_watched;
        Some(Seen { seen, of })
    }

    /// Where the reader is with it.
    #[must_use]
    pub fn standing(&self) -> Standing {
        self.facts().standing()
    }

    /// Its bar, if it has one.
    #[must_use]
    pub fn progress(&self) -> Option<Progress> {
        self.facts().bar()
    }

    fn facts(&self) -> Facts {
        Facts {
            kind: self.media_type,
            status: self.status,
            aired: self.aired(),
            episodes: self.episodes(),
            pages: (self.pages_read, self.pages_total),
        }
    }

    /// Takes over the status and the count a write answered, and what they leave to see: what the server says of that
    /// comes with the entry, a moment later.
    pub fn move_to(&mut self, status: Status, watched: i32) {
        if let Some((aired, left)) = self.episodes_aired.zip(self.episodes_left) {
            let left = match (status, self.status) {
                (Status::Completed, _) => 0,
                (_, Status::Completed) => aired - watched,
                _ => left - (watched - self.episodes_watched),
            };
            self.episodes_left = Some(left.clamp(0, aired.max(0)));
        }
        self.status = status;
        self.episodes_watched = watched;
    }

    /// Whether removing it loses something the reader put in: a grade, progress, notes, or having begun it.
    #[must_use]
    pub fn has_marks(&self) -> bool {
        self.rating.is_some_and(|rating| rating != 0)
            || self.episodes_watched != 0
            || self.pages_read != 0
            || self.notes.as_ref().is_some_and(|notes| !notes.is_empty())
            || self.status != Status::WantToWatch
    }
}

impl FeedEntry {
    /// The episodes seen of those that have aired; `None` when none has, or when the server doesn't say.
    #[must_use]
    pub fn aired(&self) -> Option<Seen> {
        Seen::of_aired(self.episodes_aired, self.episodes_left)
    }
}

impl MediaKey {
    /// The title's bar, if it has one; `None` too when the server doesn't say how far the reader is.
    #[must_use]
    pub fn progress(&self) -> Option<Progress> {
        let aired = Seen::of_aired(self.episodes_aired, self.episodes_left);
        let facts = Facts {
            kind: self.media_type,
            status: self.status?,
            aired,
            episodes: aired,
            pages: (self.pages_read.unwrap_or(0), self.pages_total),
        };
        facts.bar()
    }
}

#[cfg(test)]
mod tests {
    use serde_json::{Value, json};

    use super::{Progress, Seen, Standing};
    use crate::{Entry, Kind, MediaKey, Status};

    /// A series of 18 announced episodes, with `fields` laid over it.
    fn entry(fields: &Value) -> Entry {
        let mut whole = json!({
            "id": 1, "media_type": "tv_show", "title_id": 2, "title": "A", "display_title": "A", "status": "watching",
            "is_favorite": false, "total_episodes": 18, "episodes_watched": 9,
            "created_at": "2026-12-24T20:15:30Z", "updated_at": "2026-12-24T20:15:30Z"
        });
        lay(&mut whole, fields);
        serde_json::from_value(whole).expect("a library entry")
    }

    fn key(fields: &Value) -> MediaKey {
        let mut whole = json!({"media_type": "tv_show", "title_id": 2, "title": "A", "url": null});
        lay(&mut whole, fields);
        serde_json::from_value(whole).expect("a library key")
    }

    fn lay(whole: &mut Value, fields: &Value) {
        let whole = whole.as_object_mut().expect("an object");
        whole.extend(fields.as_object().expect("an object").clone());
    }

    fn at(share: f64, status: Status) -> Progress {
        let standing = Standing::At(status);
        Progress { share, standing }
    }

    const UP_TO_DATE: Option<Progress> = Some(Progress {
        share: 1.0,
        standing: Standing::UpToDate,
    });

    #[test]
    fn only_episodes_that_aired_count() {
        let show = entry(&json!({"episodes_aired": 12, "episodes_left": 3}));
        assert_eq!(show.episodes(), Some(Seen { seen: 9, of: 12 }));
        assert_eq!(show.progress(), Some(at(0.75, Status::Watching)));
    }

    #[test]
    fn a_special_watched_is_no_regular_episode_seen() {
        let show = json!({"episodes_watched": 12, "episodes_aired": 12, "episodes_left": 1});
        assert!(!entry(&show).aired().expect("known").is_all());
    }

    #[test]
    fn with_every_aired_episode_seen_a_series_is_up_to_date_and_keeps_its_status() {
        let show = entry(&json!({"episodes_aired": 9, "episodes_left": 0}));
        assert_eq!(show.progress(), UP_TO_DATE);
        assert_eq!(Standing::UpToDate.painted_as(), Status::Completed);
        assert_eq!(show.status, Status::Watching);
    }

    #[test]
    fn a_paused_or_dropped_series_stays_that_with_nothing_left_to_see() {
        for status in [Status::Paused, Status::Dropped] {
            let fields = json!({"status": status.wire(), "episodes_aired": 9, "episodes_left": 0});
            assert_eq!(entry(&fields).progress(), Some(at(1.0, status)));
            assert_eq!(key(&fields).progress(), Some(at(1.0, status)));
        }
    }

    #[test]
    fn nobody_is_up_to_date_with_a_series_that_hasnt_begun() {
        let show = entry(&json!({"episodes_watched": 0, "episodes_aired": 0, "episodes_left": 0}));
        assert_eq!((show.episodes(), show.progress()), (None, None));
        assert_eq!(show.standing(), Standing::At(Status::Watching));
    }

    #[test]
    fn without_the_aired_count_all_announced_episodes_count() {
        assert_eq!(
            entry(&json!({})).progress(),
            Some(at(0.5, Status::Watching))
        );
        let over = json!({"status": "paused", "episodes_watched": 40});
        assert_eq!(entry(&over).progress(), Some(at(1.0, Status::Paused)));
        let whole = json!({"episodes_watched": 18});
        assert_eq!(entry(&whole).progress(), Some(at(1.0, Status::Watching)));
        assert_eq!(entry(&json!({"total_episodes": null})).progress(), None);
    }

    #[test]
    fn a_planned_series_and_an_unfinished_film_have_no_bar() {
        assert_eq!(entry(&json!({"status": "want_to_watch"})).progress(), None);
        assert_eq!(entry(&json!({"media_type": "film"})).progress(), None);
    }

    #[test]
    fn a_finished_title_has_a_full_bar() {
        for kind in Kind::ALL {
            let done =
                json!({"media_type": kind.wire(), "status": "completed", "episodes_watched": 0});
            assert_eq!(entry(&done).progress(), Some(at(1.0, Status::Completed)));
            assert_eq!(key(&done).progress(), Some(at(1.0, Status::Completed)));
        }
    }

    #[test]
    fn a_book_goes_by_its_pages() {
        let book = |read, total: Option<i32>| {
            let fields = json!({"media_type": "book", "status": "watching", "pages_read": read, "pages_total": total});
            let (entry, key) = (entry(&fields).progress(), key(&fields).progress());
            assert_eq!(entry, key);
            entry
        };
        assert_eq!(book(125, Some(500)), Some(at(0.25, Status::Watching)));
        assert_eq!(book(600, Some(500)), Some(at(1.0, Status::Watching)));
        assert_eq!(book(5, None), None);
    }

    #[test]
    fn a_key_has_the_bar_of_its_entry_and_none_from_an_older_server() {
        let counts = json!({"status": "watching", "episodes_aired": 12, "episodes_left": 3});
        assert_eq!(key(&counts).progress(), entry(&counts).progress());
        let old = key(&json!({}));
        assert_eq!(
            (old.entry_id, old.status, old.progress()),
            (None, None, None)
        );
    }

    #[test]
    fn a_write_moves_what_is_left_until_the_server_says_it() {
        let left = |status, watched| {
            // one of the ten watched is a special
            let fields = json!({"episodes_watched": 10, "episodes_aired": 12, "episodes_left": 3});
            let mut show = entry(&fields);
            show.move_to(status, watched);
            assert_eq!((show.status, show.episodes_watched), (status, watched));
            show.episodes_left
        };
        assert_eq!(left(Status::Watching, 11), Some(2));
        assert_eq!(left(Status::Watching, 9), Some(4));
        assert_eq!(left(Status::Watching, 40), Some(0));
        assert_eq!(left(Status::Completed, 10), Some(0));
        let mut done =
            entry(&json!({"status": "completed", "episodes_aired": 12, "episodes_left": 0}));
        done.move_to(Status::Watching, 0);
        assert_eq!(done.episodes_left, Some(12));
        let mut old = entry(&json!({}));
        old.move_to(Status::Watching, 10);
        assert_eq!(old.episodes_left, None);
    }

    #[test]
    fn only_a_planned_title_without_anything_noted_loses_nothing() {
        let planned =
            json!({"status": "want_to_watch", "episodes_watched": 0, "rating": 0, "notes": ""});
        assert!(!entry(&planned).has_marks());
        for noted in [
            json!({"rating": 80}),
            json!({"episodes_watched": 1}),
            json!({"pages_read": 12}),
            json!({"notes": "from a friend"}),
            json!({"status": "dropped"}),
        ] {
            let mut fields = planned.clone();
            lay(&mut fields, &noted);
            assert!(entry(&fields).has_marks(), "{noted}");
        }
    }
}
