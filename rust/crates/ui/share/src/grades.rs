/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 14:25:05.972725
+ Revised: 	2026/12/28 08:39:24.193498
*/

//! A series' grades as the sheet gets them: whose there are, and how to load them once somebody picks their grid.

use std::collections::BTreeMap;
use std::fmt;
use std::pin::Pin;
use std::rc::Rc;

use renar_share::{GridCard, SeasonGrades};

/// Somebody whose grades the grid can show.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Whose {
    /// What it goes by in [`SeriesGrades`].
    pub key: &'static str,
    /// Its name, a text to translate.
    pub name: &'static str,
}

/// The card of the grid without the series' name, and its grades, by the key of whose they are. Whose couldn't be loaded
/// isn't there.
pub type SeriesGrades = BTreeMap<&'static str, (GridCard, Vec<SeasonGrades>)>;

type Loading = Pin<Box<dyn Future<Output = Option<SeriesGrades>>>>;

/// The grades of a series, to be loaded.
#[derive(Clone)]
pub struct GradesOf {
    pub(crate) whose: Vec<Whose>,
    pub(crate) first: &'static str,
    load: Rc<dyn Fn() -> Loading>,
}

impl GradesOf {
    /// The grades of `whose`, starting with those kept under `first`. `load` answers `None` when none can be had. It
    /// is called again when the reader asks for those that are missing, and may be after the screen that gave it is gone.
    pub fn new(
        whose: Vec<Whose>,
        first: &'static str,
        load: impl Fn() -> Loading + 'static,
    ) -> Self {
        Self {
            whose,
            first,
            load: Rc::new(load),
        }
    }

    /// The same, starting with those kept under `first`.
    #[must_use]
    pub fn starting_with(self, first: &'static str) -> Self {
        Self { first, ..self }
    }

    pub(crate) fn load(&self) -> Loading {
        (self.load)()
    }
}

impl fmt::Debug for GradesOf {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let mut shown = f.debug_struct("GradesOf");
        shown
            .field("whose", &self.whose)
            .field("first", &self.first);
        shown.finish_non_exhaustive()
    }
}

impl PartialEq for GradesOf {
    fn eq(&self, other: &Self) -> bool {
        self.first == other.first && Rc::ptr_eq(&self.load, &other.load)
    }
}
