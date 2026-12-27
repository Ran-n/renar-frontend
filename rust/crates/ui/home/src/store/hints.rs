/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:30.171355
+ Revised: 	2026/12/25 02:50:30.171355
*/

//! The line under a book that says it is also a film or a series.

use dioxus::prelude::*;
use renar_model_api::{Adaptation, CatalogKind};
use renar_platform_api::Api;
use renar_ui_shared::spawn_in;

use super::Home;
use crate::session::is_over;

impl Home {
    /// The line about the screen versions of the book `title`, once known.
    pub fn hint(self, title: i64) -> Option<&'static str> {
        self.hints.read().get(&title).copied().flatten()
    }

    /// Asks what the book `title` became on screen, unless it is known. A failure says nothing, as the line is only an
    /// extra, and the next visit asks again.
    pub fn ask_hint(mut self, title: i64) {
        if self.hints.peek().contains_key(&title) {
            return;
        }
        spawn_in(self.hints.origin_scope(), async move {
            let answer = consume_context::<Api>().adaptations(title).await;
            let hint = match answer {
                Ok(links) => screen_hint(&links),
                Err(error) if error.is_missing() => None, // a book typed by hand has no links
                Err(error) if is_over(&error) => return,
                Err(error) => {
                    tracing::warn!(%error, "could not load a book's screen versions");
                    return;
                }
            };
            self.hints.write().insert(title, hint);
        });
    }
}

/// The line about a book's screen versions, in English, a text to translate.
fn screen_hint(links: &[Adaptation]) -> Option<&'static str> {
    let has = |kind| links.iter().any(|link| link.kind == kind);
    match (has(CatalogKind::Film), has(CatalogKind::Series)) {
        (true, true) => Some("Also on screen"),
        (true, false) => Some("Also a film"),
        (false, true) => Some("Also a series"),
        (false, false) => None,
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::Adaptation;
    use serde_json::json;

    use super::screen_hint;

    #[test]
    fn a_book_says_what_it_became_on_screen() {
        let hint = |kinds: &[&str]| {
            let link = |kind| -> Adaptation {
                serde_json::from_value(json!({
                    "id": 1, "type": kind, "title": "Winter Meridian", "match": "direct", "in_library": false
                }))
                .expect("a link")
            };
            screen_hint(&kinds.iter().map(link).collect::<Vec<_>>())
        };
        assert_eq!(hint(&["film", "film"]), Some("Also a film"));
        assert_eq!(hint(&["series", "book"]), Some("Also a series"));
        assert_eq!(hint(&["film", "series"]), Some("Also on screen"));
        assert_eq!(hint(&["book"]), None);
        assert_eq!(hint(&[]), None);
    }
}
