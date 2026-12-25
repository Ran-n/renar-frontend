/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.906290
+ Revised: 	2026/12/25 10:20:09.466153
*/

//! How Explore gets its titles: what was answered last time shows at once, and the new answer takes its place.

use dioxus::prelude::*;
use futures_util::future::join;
use renar_model_api::Found;
use renar_platform_api::{Api, ApiError};
use renar_ui_shared::{Toasts, Words};

use crate::ask::Ask;
use crate::fetch::{Answer, fetch, grades};
use crate::store::Explore;

/// Answers kept to show at once when the same is asked again.
const KEPT: usize = 32;

impl Explore {
    /// What the screen asks for now. An effect that calls it runs again when that changes.
    pub fn ask(self) -> Ask {
        drop(self.searches.read());
        Ask {
            filters: *self.filters.read(),
            search: self.typed.now(),
            lang: consume_context::<Words>().lang(),
        }
    }

    /// Asks again after a failure.
    pub fn retry(self) {
        self.load(self.ask());
    }

    /// Shows what was last answered to `ask`, and asks again behind it.
    pub fn load(mut self, ask: Ask) {
        let load = *self.load.peek() + 1;
        self.load.set(load);
        let kept = self
            .kept
            .peek()
            .iter()
            .find(|(asked, _)| *asked == ask)
            .map(|(_, rows)| rows.clone());
        self.problem.set(None);
        self.show(kept);
        self.run(async move {
            let api = consume_context::<Api>();
            // the titles come with the marks of those already in the library
            let (answer, ()) = join(fetch(&api, &ask), self.owned.learn(&api)).await;
            let is_newest = *self.load.peek() == load;
            match (is_newest, answer) {
                (true, Ok(answer)) => self.answered(ask, answer, &api).await,
                (true, Err(error)) => self.failed(error),
                (false, Ok(_)) => {}
                (false, Err(error)) => {
                    is_over(&error);
                }
            }
        });
    }

    /// Titles that are already on screen stay as they are: nothing is drawn again.
    fn show(mut self, rows: Option<Vec<Found>>) {
        if *self.rows.peek() != rows {
            self.rows.set(rows);
        }
    }

    async fn answered(mut self, ask: Ask, answer: Answer, api: &Api) {
        let ids: Vec<_> = answer.rows.iter().map(|row| row.id).collect();
        {
            let mut kept = self.kept.write();
            kept.retain(|(asked, _)| *asked != ask);
            if kept.len() == KEPT {
                kept.remove(0);
            }
            kept.push((ask, answer.rows.clone()));
        }
        self.show(Some(answer.rows));
        if let Some(error) = answer.no_books {
            self.complain(&error);
        }
        match grades(api, &ids).await {
            Ok(new) => self.grades.write().extend(new),
            Err(error) => {
                tracing::warn!(%error, "the readers' grades didn't come; the catalog's are shown");
                let mut grades = self.grades.write();
                for id in ids {
                    grades.entry(id).or_default();
                }
            }
        }
    }

    fn failed(mut self, error: ApiError) {
        if self.rows.peek().is_some() {
            self.complain(&error);
        } else if !is_over(&error) {
            self.problem.set(Some(error));
        }
    }

    /// Says what went wrong under what stays on screen, unless the reader has left the screen.
    fn complain(self, error: &ApiError) {
        if !is_over(error) && *self.is_open.peek() {
            let text = consume_context::<Words>().error(error);
            consume_context::<Toasts>().complain(text);
        }
    }
}

/// Whether `error` is only the end of the session: it signs out, and nothing else is to be said.
pub fn is_over(error: &ApiError) -> bool {
    matches!(error, ApiError::SessionOver) || renar_ui_auth::ended(error)
}
