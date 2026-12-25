/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:29.454812
+ Revised: 	2026/12/25 02:50:29.454812
*/

//! What a change made on another screen does to Home's list before it is loaded again.

use renar_model_api::{Entry, Status};
use renar_ui_shared::Change;

/// `rows` after `change`, or `None` when it doesn't touch them. An entry new to the list waits for the next load, which
/// knows its place.
pub fn merged(rows: &[Entry], change: &Change) -> Option<Vec<Entry>> {
    let id = match change {
        Change::Entry(entry) => entry.id,
        Change::Removed(id) => *id,
        Change::Everything => return None,
    };
    let at = rows.iter().position(|row| row.id == id)?;
    let mut rows = rows.to_vec();
    match change {
        Change::Entry(entry) if entry.status == Status::Watching => {
            let known = &rows[at];
            let mut fresh = (**entry).clone();
            if known.title_id == fresh.title_id {
                // a single entry can come with its title in another language than the list's
                fresh.display_title.clone_from(&known.display_title);
            }
            rows[at] = fresh;
        }
        _ => drop(rows.remove(at)),
    }
    Some(rows)
}

#[cfg(test)]
mod tests {
    use renar_ui_shared::Change;
    use serde_json::{Value, json};

    use super::merged;
    use crate::testing::entry;

    fn changed(fields: &Value) -> Change {
        Change::Entry(Box::new(entry(fields)))
    }

    #[test]
    fn a_changed_entry_keeps_its_place_and_its_name() {
        let rows = [
            entry(&json!({"display_title": "Meridiano"})),
            entry(&json!({"id": 2})),
        ];
        let after = merged(&rows, &changed(&json!({"episodes_watched": 4}))).expect("a new list");
        assert_eq!(after.len(), 2);
        assert_eq!(after[0].episodes_watched, 4);
        assert_eq!(after[0].display_title, "Meridiano");
    }

    #[test]
    fn an_entry_no_longer_under_way_leaves() {
        let rows = [entry(&json!({})), entry(&json!({"id": 2}))];
        for change in [changed(&json!({"status": "completed"})), Change::Removed(1)] {
            let after = merged(&rows, &change).expect("a new list");
            assert_eq!(after.iter().map(|row| row.id).collect::<Vec<_>>(), [2]);
        }
    }

    #[test]
    fn other_entries_change_nothing() {
        let rows = [entry(&json!({}))];
        for change in [
            changed(&json!({"id": 9})),
            Change::Removed(9),
            Change::Everything,
        ] {
            assert_eq!(merged(&rows, &change), None);
        }
    }
}
