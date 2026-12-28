/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:30.208331
+ Revised: 	2026/12/28 05:51:19.709379
*/

//! Marking what a card shows as watched.

use dioxus::prelude::*;
use renar_model_api::{Entry, Kind};
use renar_platform_api::Api;
use renar_ui_shared::{Toasts, spawn_in, write_entry};

use super::Home;
use crate::next_episode::{is_caught_up, mark_next};
use crate::session::is_over;

impl Home {
    /// Marks the next episode of `entry`, or the film, once however often it is pressed.
    pub fn mark(mut self, entry: Entry) {
        if self.busy.peek().contains(&entry.id) {
            return;
        }
        self.busy.write().push(entry.id);
        spawn_in(self.busy.origin_scope(), async move {
            let api = consume_context::<Api>();
            let id = entry.id;
            let marking = async move { mark_next(&api, &entry).await };
            let answer = write_entry(id, marking, |marked| Some(marked)).await;
            self.busy.write().retain(|&other| other != id);
            match answer {
                Ok(marked) => self.say_the_end(&marked),
                Err(error) if is_over(&error) => {}
                Err(error) => consume_context::<Toasts>().complain(self.words.error(&error)),
            }
        });
    }

    fn say_the_end(self, entry: &Entry) {
        if entry.media_type == Kind::TvShow && is_caught_up(entry) {
            let text = self.words.tr("That was the last episode known so far");
            consume_context::<Toasts>().say(text);
        }
    }
}
