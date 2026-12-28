/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:31.132975
+ Revised: 	2026/12/28 12:19:21.204987
*/

//! The rows of the shelf, and what one change does to them. No server and no screen here.

use std::collections::HashSet;
use std::ops::Deref;
use std::rc::Rc;

use renar_model_api::Entry;
use renar_platform_api::{LibraryFilter, Page};

/// An entry on the shelf. Two copies of the same one are told apart without reading them, so drawing a shelf of
/// thousands again costs next to nothing.
#[derive(Debug, Clone)]
pub struct Row(Rc<Entry>);

impl From<Entry> for Row {
    fn from(entry: Entry) -> Self {
        Self(Rc::new(entry))
    }
}

impl Deref for Row {
    type Target = Entry;

    fn deref(&self) -> &Entry {
        &self.0
    }
}

impl PartialEq for Row {
    fn eq(&self, other: &Self) -> bool {
        Rc::ptr_eq(&self.0, &other.0) || self.0 == other.0
    }
}

/// Whether `entry` belongs on a shelf with `filter`. Only the server can tell whether it matches the search.
pub fn belongs(entry: &Entry, filter: &LibraryFilter) -> bool {
    filter.kind.is_none_or(|kind| kind == entry.media_type)
        && filter.status.is_none_or(|status| status == entry.status)
        && (!filter.favorites || entry.is_favorite)
}

/// What a changed entry did to the rows.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Put {
    /// It took its place.
    Changed,
    /// It left, because it no longer belongs.
    Left,
    /// They were right already.
    Same,
    /// It belongs, and only the server knows where.
    Unplaced,
}

/// Brings `rows` up to date with `row`. One that stays keeps its place, so nothing moves under the reader's finger.
pub fn put(rows: &mut Vec<Row>, row: &Row, filter: &LibraryFilter) -> Put {
    let stays = belongs(row, filter);
    match rows.iter().position(|known| known.id == row.id) {
        Some(at) if stays && rows[at] == *row => Put::Same,
        Some(at) if stays => {
            rows[at] = row.clone();
            Put::Changed
        }
        Some(at) => {
            rows.remove(at);
            Put::Left
        }
        None if stays => Put::Unplaced,
        None => Put::Same,
    }
}

/// Adds a page under the rows. An entry that moved down between two answers is there once.
pub fn add(rows: &mut Vec<Row>, page: Vec<Entry>) {
    let mut known: HashSet<_> = rows.iter().map(|row| row.id).collect();
    let new = page.into_iter().filter(|entry| known.insert(entry.id));
    rows.extend(new.map(Row::from));
}

/// `pages` of at most `size` as one. It ends at a page that came short with more after it: what follows would leave a
/// hole.
pub fn joined(pages: Vec<Page<Entry>>, size: usize) -> Page<Row> {
    let mut all = Page {
        rows: Vec::new(),
        more: false,
    };
    for page in pages {
        let is_short = page.rows.len() < size;
        all.more = page.more;
        add(&mut all.rows, page.rows);
        if is_short {
            break;
        }
    }
    all
}

#[cfg(test)]
pub mod samples {
    use renar_model_api::Entry;

    /// A series in progress.
    pub fn entry(id: i64) -> Entry {
        serde_json::from_value(serde_json::json!({
            "id": id, "media_type": "tv_show", "title": "Winter Meridian", "display_title": "Winter Meridian",
            "status": "watching", "episodes_watched": 0, "is_favorite": false,
            "created_at": "2026-12-24T20:00:00Z", "updated_at": "2026-12-24T20:00:00Z"
        }))
        .expect("a library entry")
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::{Entry, Kind, Status};
    use renar_platform_api::{LibraryFilter, Page};

    use super::samples::entry;
    use super::{Put, Row, add, belongs, joined, put};

    /// The last page.
    fn page(ids: impl IntoIterator<Item = i64>) -> Page<Entry> {
        Page {
            rows: ids.into_iter().map(entry).collect(),
            more: false,
        }
    }

    /// A page with more after it.
    fn page_of_more(ids: impl IntoIterator<Item = i64>) -> Page<Entry> {
        Page {
            more: true,
            ..page(ids)
        }
    }

    fn ids(rows: &[Row]) -> Vec<i64> {
        rows.iter().map(|row| row.id).collect()
    }

    fn watching() -> LibraryFilter {
        LibraryFilter {
            status: Some(Status::Watching),
            ..LibraryFilter::default()
        }
    }

    #[test]
    fn an_entry_that_moved_between_two_pages_is_shown_once() {
        let all = joined(vec![page_of_more([5, 4, 3]), page([3, 2, 1])], 3);
        assert_eq!((ids(&all.rows), all.more), (vec![5, 4, 3, 2, 1], false));
    }

    #[test]
    fn a_page_cut_short_ends_the_shelf_there_instead_of_leaving_a_hole() {
        let all = joined(vec![page_of_more([9, 8]), page([5, 4])], 4);
        assert_eq!((ids(&all.rows), all.more), (vec![9, 8], true));
    }

    #[test]
    fn the_next_page_never_repeats_a_row() {
        let mut rows = joined(vec![page_of_more([3, 2])], 2).rows;
        add(&mut rows, page([2, 1]).rows);
        assert_eq!(ids(&rows), [3, 2, 1]);
    }

    #[test]
    fn a_changed_entry_keeps_its_place_and_leaves_when_it_no_longer_belongs() {
        let mut rows = joined(vec![page([3, 2, 1])], 60).rows;
        let liked = Row::from(Entry {
            is_favorite: true,
            ..entry(2)
        });
        assert_eq!(put(&mut rows, &liked, &watching()), Put::Changed);
        assert!(rows[1].is_favorite);
        assert_eq!(put(&mut rows, &liked, &watching()), Put::Same);
        let finished = Row::from(Entry {
            status: Status::Completed,
            ..entry(2)
        });
        assert_eq!(put(&mut rows, &finished, &watching()), Put::Left);
        assert_eq!(ids(&rows), [3, 1]);
        assert_eq!(put(&mut rows, &finished, &watching()), Put::Same);
    }

    #[test]
    fn a_new_entry_that_belongs_waits_for_its_place() {
        let mut rows = Vec::new();
        assert_eq!(
            put(&mut rows, &Row::from(entry(7)), &watching()),
            Put::Unplaced
        );
        assert!(rows.is_empty());
    }

    #[test]
    fn a_shelf_holds_only_its_kind_and_its_favourites() {
        let film = LibraryFilter {
            kind: Some(Kind::Film),
            ..LibraryFilter::default()
        };
        let liked = LibraryFilter {
            favorites: true,
            ..LibraryFilter::default()
        };
        assert!(belongs(&entry(1), &LibraryFilter::default()));
        assert!(!belongs(&entry(1), &film) && !belongs(&entry(1), &liked));
    }
}
