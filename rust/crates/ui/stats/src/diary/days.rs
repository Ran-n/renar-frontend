/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:41.978027
+ Revised: 	2026/12/25 02:50:41.978027
*/

//! Which rows of the diary open a new day.

use jiff::civil::Date;
use renar_model_api::DiaryEntry;

use crate::day_of;

/// For each of `rows` the day it opens, or `None` when the row before it is of the same day.
pub fn openings(rows: &[DiaryEntry]) -> Vec<Option<Date>> {
    let mut last = None;
    rows.iter()
        .map(|entry| {
            let day = Some(day_of(entry.watched_at, entry.utc_offset_minutes));
            let opens = day.filter(|_| day != last);
            last = day;
            opens
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use jiff::civil::date;
    use renar_model_api::DiaryEntry;

    use super::openings;

    fn watched(at: &str, offset: i32) -> DiaryEntry {
        serde_json::from_value(serde_json::json!({
            "type": "film", "item_id": 1, "title_id": 2, "media_type": "film", "title": "Winter Meridian",
            "watched_at": at, "utc_offset_minutes": offset
        }))
        .expect("a diary entry")
    }

    #[test]
    fn a_day_is_said_once_and_on_the_watch_s_own_clock() {
        let rows = [
            watched("2026-01-05T22:40:00Z", 120),
            watched("2026-01-05T22:10:00Z", 120),
            watched("2026-01-05T21:00:00Z", 120),
            watched("2026-01-05T09:00:00Z", 0),
        ];
        let days = openings(&rows);
        assert_eq!(
            days,
            [Some(date(2026, 1, 6)), None, Some(date(2026, 1, 5)), None]
        );
        assert!(openings(&[]).is_empty());
    }
}
