/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 05:31:36.323083
+ Revised: 	2026/12/27 05:31:36.323083
*/

//! The grid as one picture to share.

use dioxus::prelude::ReadableExt;
use renar_ui_home::episode_label::{EPISODE_LETTER, season_letter};
use renar_ui_share::wording::grades_grid;
use renar_ui_share::{GridCard, share_grid};

use super::grid::Grid;
use crate::page::words;

impl Grid {
    /// Shares the grid as it is shown, with whose grades it has. Only once it is whole: with a season missing it would
    /// misrepresent the series.
    pub fn share(self) {
        let grades = self.grades.peek();
        let Some(grades) = grades.came().filter(|_| *self.whole.peek()) else {
            return;
        };
        let columns = self.columns.peek();
        let numbered: Vec<_> = columns
            .iter()
            .map(|column| {
                let episodes = column.episodes.iter().flatten();
                let numbers = episodes.map(|episode| episode.episode).collect();
                (column.season, numbers)
            })
            .collect();
        let lang = words().lang();
        let card = GridCard {
            show_title: self.page.shown_name(),
            kind: Some(lang.tr("TV Show · Episode grades").to_owned()),
            source_label: Some(lang.tr(self.source().label).to_owned()),
            letters: (season_letter(lang), EPISODE_LETTER),
        };
        share_grid(card, grades_grid(&numbered, grades), self.page.pictures());
    }
}
