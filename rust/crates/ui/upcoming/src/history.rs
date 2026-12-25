/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.355929
+ Revised: 	2026/12/25 02:50:47.355929
*/

//! Which releases of the past were already asked for, and where the next page of them starts.

use std::collections::HashSet;

use jiff::civil::Date;
use renar_model_api::UpcomingItem;

/// What tells a release from the others.
type Key = (i64, String, Option<i32>, Option<i32>);

fn key(item: &UpcomingItem) -> Key {
    (item.item_id, item.date.clone(), item.season, item.episode)
}

/// `items` without the ones there twice.
pub fn once(items: Vec<UpcomingItem>) -> Vec<UpcomingItem> {
    let mut known = HashSet::new();
    items
        .into_iter()
        .filter(|item| known.insert(key(item)))
        .collect()
}

/// The pages read so far.
#[derive(Debug, Clone, Default)]
pub struct Pages {
    known: HashSet<Key>,
    /// The day the last page ended on.
    oldest: Option<String>,
}

impl Pages {
    /// The releases of `page`, the newest first, that no page before had.
    pub fn take(&mut self, page: Vec<UpcomingItem>) -> Vec<UpcomingItem> {
        if let Some(last) = page.last() {
            self.oldest = Some(last.date.clone());
        }
        page.into_iter()
            .filter(|item| self.known.insert(key(item)))
            .collect()
    }

    /// The next page into the past, from `fetch`, which answers what came out before a day; empty at the end.
    ///
    /// A page can end in the middle of a day, so the day it ended on is asked for again. When that brings nothing new,
    /// because the day alone fills a page, the next question steps over it.
    pub async fn older<E>(
        &mut self,
        fetch: impl AsyncFn(Option<String>) -> Result<Vec<UpcomingItem>, E>,
    ) -> Result<Vec<UpcomingItem>, E> {
        let Some(day) = self.oldest.clone() else {
            return Ok(self.take(fetch(None).await?));
        };
        if let Some(after) = day_after(&day) {
            let new = self.take(fetch(Some(after)).await?);
            if !new.is_empty() {
                return Ok(new);
            }
        }
        Ok(self.take(fetch(Some(day)).await?))
    }
}

fn day_after(day: &str) -> Option<String> {
    let day: Date = day.parse().ok()?;
    Some(day.tomorrow().ok()?.to_string())
}

#[cfg(test)]
mod tests {
    use std::cell::RefCell;

    use futures_util::FutureExt;
    use renar_model_api::UpcomingItem;

    use super::{Pages, once};

    fn item(item_id: i64, date: &str) -> UpcomingItem {
        UpcomingItem {
            item_id,
            date: date.into(),
            ..UpcomingItem::default()
        }
    }

    fn ids(items: &[UpcomingItem]) -> Vec<i64> {
        items.iter().map(|item| item.item_id).collect()
    }

    /// The next page when the server's answers are `answers`, and the days it was asked for.
    fn next(pages: &mut Pages, answers: Vec<Vec<UpcomingItem>>) -> (Vec<i64>, Vec<Option<String>>) {
        let (asked, answers) = (RefCell::new(Vec::new()), RefCell::new(answers.into_iter()));
        let fetch = async |before: Option<String>| {
            asked.borrow_mut().push(before);
            Ok::<_, ()>(answers.borrow_mut().next().unwrap_or_default())
        };
        let page = pages.older(fetch).now_or_never().expect("no waiting");
        (ids(&page.expect("a page")), asked.into_inner())
    }

    #[test]
    fn the_first_page_is_the_newest_and_the_next_one_repeats_its_last_day() {
        let mut pages = Pages::default();
        let (first, asked) = next(
            &mut pages,
            vec![vec![item(1, "2026-03-05"), item(2, "2026-03-04")]],
        );
        assert_eq!((first, asked), (vec![1, 2], vec![None]));
        let (second, asked) = next(
            &mut pages,
            vec![vec![item(2, "2026-03-04"), item(3, "2026-03-04")]],
        );
        assert_eq!((second, asked), (vec![3], vec![Some("2026-03-05".into())]));
    }

    #[test]
    fn a_day_longer_than_a_page_is_stepped_over() {
        let mut pages = Pages::default();
        pages.take(vec![item(1, "2026-03-01")]);
        let answers = vec![vec![item(1, "2026-03-01")], vec![item(2, "2026-02-28")]];
        let (page, asked) = next(&mut pages, answers);
        let days = vec![Some("2026-03-02".into()), Some("2026-03-01".into())];
        assert_eq!((page, asked), (vec![2], days));
    }

    #[test]
    fn the_end_is_an_empty_page() {
        let mut pages = Pages::default();
        pages.take(vec![item(1, "2026-03-01")]);
        assert_eq!(next(&mut pages, Vec::new()).0, Vec::<i64>::new());
    }

    #[test]
    fn a_release_there_twice_is_kept_once() {
        let items = once(vec![
            item(1, "2026-03-01"),
            item(1, "2026-03-01"),
            item(1, "2026-03-02"),
        ]);
        assert_eq!(items.len(), 2);
    }
}
