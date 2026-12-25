/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:43.868431
+ Revised: 	2026/12/25 02:50:43.868431
*/

//! The comments on screen: finding one in its thread, and putting pages together.

use std::collections::HashSet;

use renar_model_api::Comment;

/// Comments the server gives at a time, each with its replies.
pub const PAGE: usize = 100;

/// The comment `id`, however deep it is.
pub fn find(rows: &[Comment], id: i64) -> Option<&Comment> {
    rows.iter().find_map(|row| {
        if row.id == id {
            Some(row)
        } else {
            find(&row.replies, id)
        }
    })
}

/// Runs `edit` on the comment `id`, however deep it is.
pub fn change(rows: &mut [Comment], id: i64, edit: &mut dyn FnMut(&mut Comment)) {
    for row in rows {
        if row.id == id {
            edit(row);
            return;
        }
        change(&mut row.replies, id, edit);
    }
}

/// The reader's own rating is on each of their comments: it is now `rating`.
pub fn rate_mine(rows: &mut [Comment], rating: Option<i32>) {
    for row in rows {
        if row.mine {
            row.author_rating = rating;
        }
        rate_mine(&mut row.replies, rating);
    }
}

/// Whether `first`, just loaded, has the same comments in the same order as the first page of `shown`.
pub fn is_same_page(first: &[Comment], shown: &[Comment]) -> bool {
    let ids = |rows: &[Comment]| rows.iter().take(PAGE).map(|row| row.id).collect::<Vec<_>>();
    ids(first) == ids(shown)
}

/// `shown` with `more` after it. A new comment moves the pages by one, so one of them can come twice.
pub fn joined(mut shown: Vec<Comment>, more: Vec<Comment>) -> Vec<Comment> {
    let known: HashSet<i64> = shown.iter().map(|row| row.id).collect();
    shown.extend(more.into_iter().filter(|row| !known.contains(&row.id)));
    shown
}

#[cfg(test)]
mod tests {
    use renar_model_api::Comment;

    use super::{PAGE, change, find, is_same_page, joined, rate_mine};

    fn comment(id: i64, replies: Vec<Comment>) -> Comment {
        Comment {
            id,
            replies,
            ..Comment::default()
        }
    }

    fn many(ids: impl IntoIterator<Item = i64>) -> Vec<Comment> {
        ids.into_iter().map(|id| comment(id, Vec::new())).collect()
    }

    #[test]
    fn a_reply_deep_in_a_thread_is_found() {
        let mut rows = vec![comment(1, vec![comment(2, vec![comment(3, vec![])])])];
        change(&mut rows, 3, &mut |row| row.likes = 5);
        assert_eq!(rows[0].replies[0].replies[0].likes, 5);
        assert_eq!(rows[0].likes, 0);
        assert_eq!(find(&rows, 3).map(|row| row.likes), Some(5));
        assert!(find(&rows, 4).is_none());
    }

    #[test]
    fn only_the_reader_s_comments_take_the_new_rating() {
        let mine = Comment {
            mine: true,
            ..comment(2, vec![])
        };
        let mut rows = vec![comment(1, vec![mine])];
        rate_mine(&mut rows, Some(80));
        assert_eq!(rows[0].author_rating, None);
        assert_eq!(rows[0].replies[0].author_rating, Some(80));
    }

    #[test]
    fn later_pages_stay_only_under_the_same_first_one() {
        let size = i64::try_from(PAGE).expect("a small number");
        let shown = many(0..size + 20);
        assert!(is_same_page(&many(0..size), &shown));
        assert!(!is_same_page(&many(1..=size), &shown));
        assert!(!is_same_page(&many(0..size - 1), &shown));
    }

    #[test]
    fn a_comment_in_two_pages_is_shown_once() {
        let ids: Vec<_> = joined(many([5, 4]), many([4, 3]))
            .iter()
            .map(|row| row.id)
            .collect();
        assert_eq!(ids, [5, 4, 3]);
    }
}
