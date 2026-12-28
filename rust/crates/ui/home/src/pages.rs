/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:29.587399
+ Revised: 	2026/12/28 09:28:27.051445
*/

//! The page a book is at, moved by quick taps before the server knows. Several taps go out as one save.

/// A book's pages: where the server has it, and where the card shows it.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Pages {
    saved: i32,
    shown: i32,
    total: Option<i32>,
    /// Every tap so far: a save that ends after a newer tap must not undo it.
    taps: u64,
}

impl Pages {
    /// A book at page `saved` of `total`.
    pub fn new(saved: i32, total: Option<i32>) -> Self {
        Self {
            saved,
            shown: saved,
            total: total.filter(|&total| total > 0),
            taps: 0,
        }
    }

    /// The page on screen.
    pub const fn shown(self) -> i32 {
        self.shown
    }

    /// The book's length, when it is known.
    pub const fn total(self) -> Option<i32> {
        self.total
    }

    /// The number of the newest tap.
    pub const fn newest_tap(self) -> u64 {
        self.taps
    }

    /// Whether the reader is at the end.
    pub fn at_the_end(self) -> bool {
        self.total.is_some_and(|total| self.shown >= total)
    }

    /// The reader is at `page` before the server knows: one they typed. Never past the end.
    pub fn go_to(&mut self, page: i32) {
        self.shown = self.total.map_or(page, |total| page.min(total));
    }

    /// Moves `pages` on, never past the end, and answers the tap's number.
    pub fn tap(&mut self, pages: i32) -> u64 {
        self.go_to(self.shown.saturating_add(pages));
        self.taps += 1;
        self.taps
    }

    /// What to send once `tap` has waited: nothing after a newer one, or when the server has it already.
    pub const fn to_send(self, tap: u64) -> Option<i32> {
        if self.taps == tap && self.shown != self.saved {
            Some(self.shown)
        } else {
            None
        }
    }

    /// The server took a page sent when `tap` was the newest. Answers whether it still is: a newer one reports for
    /// itself.
    pub const fn took(&mut self, tap: u64, saved: i32) -> bool {
        self.saved = saved;
        let settled = self.taps == tap;
        if settled {
            self.shown = saved;
        }
        settled
    }

    /// A save sent when `tap` was the newest failed. Answers whether the card is back at the page the server has.
    pub const fn failed(&mut self, tap: u64) -> bool {
        let settled = self.taps == tap;
        if settled {
            self.shown = self.saved;
        }
        settled
    }

    /// The entry was loaded again. Taps not saved yet stay on screen.
    pub fn reload(&mut self, saved: i32, total: Option<i32>) {
        let taps = self.taps;
        let waiting = (self.shown != self.saved).then_some(self.shown);
        *self = Self::new(saved, total);
        self.taps = taps;
        self.shown = waiting.unwrap_or(saved);
    }
}

#[cfg(test)]
mod tests {
    use super::Pages;

    #[test]
    fn taps_add_up_to_one_save_and_stop_at_the_end() {
        let mut pages = Pages::new(50, Some(80));
        let first = pages.tap(10);
        let second = pages.tap(25);
        assert_eq!(pages.shown(), 80);
        assert!(pages.at_the_end());
        assert_eq!(pages.to_send(first), None);
        assert_eq!(pages.to_send(second), Some(80));
        let again = pages.tap(10);
        assert!(pages.took(again, 80));
        assert_eq!(pages.to_send(again), None);
    }

    #[test]
    fn a_book_of_unknown_length_never_ends() {
        let mut pages = Pages::new(990, Some(0));
        pages.tap(25);
        assert_eq!((pages.shown(), pages.total()), (1015, None));
        assert!(!pages.at_the_end());
    }

    #[test]
    fn an_answer_to_an_older_save_leaves_a_newer_tap_on_screen() {
        let mut pages = Pages::new(0, None);
        let first = pages.tap(10);
        let second = pages.tap(10);
        assert!(!pages.took(first, 10));
        assert_eq!((pages.shown(), pages.to_send(second)), (20, Some(20)));
        assert!(pages.failed(second));
        assert_eq!(pages.shown(), 10);
    }

    #[test]
    fn a_reload_keeps_a_tap_that_waits_and_takes_the_page_otherwise() {
        let mut pages = Pages::new(10, None);
        pages.reload(30, Some(100));
        assert_eq!((pages.shown(), pages.total()), (30, Some(100)));
        let tap = pages.tap(10);
        pages.reload(35, Some(100));
        assert_eq!((pages.shown(), pages.to_send(tap)), (40, Some(40)));
    }
}
