/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 05:36:15.866465
+ Revised: 	2026/12/28 05:36:15.866465
*/

//! Pictures the device had no room for, in memory until the page takes them. One it no longer shows is never taken, so
//! there is a limit, and the oldest go first: the page asks again for one it misses.

use std::collections::VecDeque;

use crate::Picture;

/// Some hundred posters.
const LIMIT: usize = 16 * 1024 * 1024;

/// The pictures by their path, the oldest first.
#[derive(Default)]
pub struct Unsaved(VecDeque<(String, Picture)>);

impl Unsaved {
    /// Keeps `picture` as the one at `path`. The newest stays however large it is.
    pub fn add(&mut self, path: &str, picture: Picture) {
        self.take(path);
        self.0.push_back((path.to_owned(), picture));
        while self.0.len() > 1 && self.size() > LIMIT {
            self.0.pop_front();
        }
    }

    /// Hands out the picture at `path`, which is then no longer here.
    pub fn take(&mut self, path: &str) -> Option<Picture> {
        let at = self.0.iter().position(|(known, _)| known == path)?;
        self.0.remove(at).map(|(_, picture)| picture)
    }

    fn size(&self) -> usize {
        self.0.iter().map(|(_, picture)| picture.bytes.len()).sum()
    }
}

#[cfg(test)]
mod tests {
    use super::{LIMIT, Unsaved};
    use crate::Picture;

    fn picture(size: usize) -> Picture {
        Picture {
            bytes: vec![0; size],
            kind: "image/jpeg",
        }
    }

    #[test]
    fn the_oldest_go_when_they_are_too_many_bytes() {
        let mut unsaved = Unsaved::default();
        for name in ["one", "two", "one", "three"] {
            unsaved.add(name, picture(LIMIT / 2));
        }
        assert_eq!(unsaved.size(), LIMIT);
        assert!(unsaved.take("two").is_none());
        assert!(unsaved.take("one").is_some() && unsaved.take("three").is_some());
        assert_eq!(unsaved.size(), 0);
    }

    #[test]
    fn one_larger_than_the_limit_is_still_shown() {
        let mut unsaved = Unsaved::default();
        unsaved.add("small", picture(1));
        unsaved.add("large", picture(LIMIT + 1));
        assert!(unsaved.take("small").is_none());
        assert!(unsaved.take("large").is_some());
    }
}
