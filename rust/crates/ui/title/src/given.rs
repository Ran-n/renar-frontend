/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:45:57.178502
+ Revised: 	2026/12/25 13:45:57.178502
*/

//! What the page hands to the ratings on it, which would otherwise ask the server for the same again.

use std::rc::Rc;

use dioxus::prelude::*;
use renar_model_api::Episode;
use renar_ui_talk::{Given, Mine};

use crate::history::{History, Spot};
use crate::page::{Answer, Page};

/// Provides what `page` knows to the ratings drawn on it.
pub fn use_given(page: &Page) {
    let page = *page;
    let episode = use_callback(move |spot| page.loaded(spot));
    let mine = use_callback(move |spot| {
        let history = page.history.peek();
        history.came().map(|history| mine_of(history, spot))
    });
    use_context_provider(|| Given { episode, mine });
}

fn mine_of(history: &History, spot: Option<Spot>) -> Mine {
    let Some(spot) = spot else {
        return Mine {
            again: Some(history.summary.rewatches),
            rating: None,
        };
    };
    let row = history.watched.get(&spot);
    Mine {
        again: row.map(|row| row.rewatch_count),
        rating: row.and_then(|row| row.rating),
    }
}

impl Page {
    fn loaded(self, (season, number): Spot) -> Option<Rc<Episode>> {
        let seasons = self.seasons.peek();
        let episodes = seasons.get(&season).and_then(Answer::came)?;
        let mut episodes = episodes.iter();
        episodes.find(|episode| episode.episode == number).cloned()
    }
}
