/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:30.405447
+ Revised: 	2026/12/25 02:50:30.405447
*/

//! The words for reading: a book's statuses and the page the reader is at.

use renar_model_api::{Entry, Status};
use renar_model_i18n::{Lang, fill};

/// No book has a page with more digits.
const MOST_DIGITS: usize = 6;

/// A book's `status` in English, a text to translate.
#[must_use]
pub const fn status_label(status: Status) -> &'static str {
    match status {
        Status::WantToWatch => "Want to read",
        Status::Watching => "Reading",
        Status::Paused => "Paused",
        Status::Completed => "Read",
        Status::Dropped => "Dropped",
    }
}

/// What somebody does with a book they have at `status`, in English, a text to translate.
#[must_use]
pub const fn status_verb(status: Status) -> &'static str {
    match status {
        Status::WantToWatch => "wants to read",
        Status::Watching => "is reading",
        Status::Paused => "paused",
        Status::Completed => "finished reading",
        Status::Dropped => "dropped",
    }
}

fn known(total: Option<i32>) -> Option<i32> {
    total.filter(|&total| total > 0)
}

/// `page` of `total` as a whole percentage, never over 100; `None` when the length isn't known.
#[must_use]
pub fn percent(page: i32, total: Option<i32>) -> Option<i32> {
    let total = i64::from(known(total)?);
    let hundredfold = i64::from(page) * 100;
    let (whole, rest) = (hundredfold.div_euclid(total), hundredfold.rem_euclid(total));
    // a half goes to the even number, as the server rounds
    let up = 2 * rest > total || (2 * rest == total && whole % 2 == 1);
    i32::try_from(whole + i64::from(up))
        .ok()
        .map(|percent| percent.min(100))
}

/// `Page 50 of 500`, `Page 50` when the length isn't known, `None` before the first page.
#[must_use]
pub fn page_line(page: i32, total: Option<i32>, lang: Lang) -> Option<String> {
    let n = page.to_string();
    let text = match known(total) {
        _ if page == 0 => return None,
        None => fill(lang.tr("Page {n}"), &[("n", &n)]),
        Some(total) => {
            let values = [("n", n.as_str()), ("total", &*total.to_string())];
            fill(lang.tr("Page {n} of {total}"), &values)
        }
    };
    Some(text)
}

/// Home's line: `Page 50 of 500 · 10%`, also at page 0; without a known length as [`page_line`].
#[must_use]
pub fn progress_line(page: i32, total: Option<i32>, lang: Lang) -> String {
    let (Some(total), Some(percent)) = (known(total), percent(page, total)) else {
        return page_line(page, total, lang).unwrap_or_default();
    };
    let values = [
        ("n", &*page.to_string()),
        ("total", &*total.to_string()),
        ("percent", &*percent.to_string()),
    ];
    fill(lang.tr("Page {n} of {total} · {percent}%"), &values)
}

/// A library row's short line: `p. 50/500`, or `Page 50`.
#[must_use]
pub fn short_page_line(entry: &Entry, lang: Lang) -> Option<String> {
    let page = entry.pages_read;
    match known(entry.pages_total) {
        Some(total) if page != 0 => {
            let values = [("n", &*page.to_string()), ("total", &*total.to_string())];
            Some(fill(lang.tr("p. {n}/{total}"), &values))
        }
        _ => page_line(page, None, lang),
    }
}

/// `1 page`, `576 pages`.
#[must_use]
pub fn pages_text(count: i32, lang: Lang) -> String {
    let text = if count == 1 {
        lang.tr("{n} page")
    } else {
        lang.tr("{n} pages")
    };
    fill(text, &[("n", &count.to_string())])
}

/// A page somebody typed: a whole number from 0 up, and nothing else.
#[must_use]
pub fn typed_page(text: &str) -> Option<i32> {
    let text = text.trim();
    let digits = text.bytes().all(|byte| byte.is_ascii_digit());
    (digits && text.len() <= MOST_DIGITS)
        .then(|| text.parse().ok())
        .flatten()
}

#[cfg(test)]
mod tests {
    use renar_model_i18n::Lang;
    use serde_json::json;

    use super::*;
    use crate::testing::entry;

    const EN: Lang = Lang::English;

    #[test]
    fn a_percentage_needs_a_length_and_stops_at_100() {
        assert_eq!(percent(50, Some(500)), Some(10));
        assert_eq!(percent(1, Some(200)), Some(0), "0.5 goes to the even 0");
        assert_eq!(percent(3, Some(200)), Some(2), "1.5 goes to the even 2");
        assert_eq!(percent(600, Some(500)), Some(100));
        assert_eq!((percent(5, None), percent(5, Some(0))), (None, None));
    }

    #[test]
    fn the_line_says_what_is_known() {
        assert_eq!(progress_line(50, Some(500), EN), "Page 50 of 500 · 10%");
        assert_eq!(progress_line(0, Some(500), EN), "Page 0 of 500 · 0%");
        assert_eq!(progress_line(50, None, EN), "Page 50");
        assert_eq!(progress_line(0, None, EN), "");
        assert_eq!(page_line(0, Some(500), EN), None);
        assert_eq!(page_line(5, Some(9), EN).as_deref(), Some("Page 5 of 9"));
    }

    #[test]
    fn a_library_row_has_a_short_line() {
        let line = |page, total| {
            short_page_line(
                &entry(&json!({"pages_read": page, "pages_total": total})),
                EN,
            )
        };
        assert_eq!(line(50, Some(500)).as_deref(), Some("p. 50/500"));
        assert_eq!(line(50, None).as_deref(), Some("Page 50"));
        assert_eq!(line(0, Some(500)), None);
    }

    #[test]
    fn only_a_whole_number_is_a_page() {
        assert_eq!(typed_page(" 007 "), Some(7));
        assert_eq!(typed_page("0"), Some(0));
        for wrong in ["", " ", "-1", "+1", "1.5", "²", "1000000", "ten"] {
            assert_eq!(typed_page(wrong), None, "{wrong:?}");
        }
    }

    #[test]
    fn one_page_is_singular() {
        assert_eq!(pages_text(1, EN), "1 page");
        assert_eq!(pages_text(576, EN), "576 pages");
    }
}
