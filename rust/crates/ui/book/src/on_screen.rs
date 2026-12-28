/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.367358
+ Revised: 	2026/12/28 07:30:12.824910
*/

//! The films and series made from the book.

use dioxus::prelude::*;
use renar_model_api::{Adaptation, AdaptationMatch};
use renar_platform_api::{Api, ApiError, PictureSize, sized};
use renar_ui_shared::{Change, Nav, Opening, Picture, Screen, symbol_of, use_changes, use_words};
use renar_ui_talk::{Home, is_over, use_home};

/// The size of a poster in the row.
const POSTER: PictureSize = PictureSize("w342");

#[derive(Clone, Copy)]
struct Links {
    title: i64,
    found: Signal<Vec<Adaptation>>,
    home: Home,
}

/// In the order they came out; the ones without a year first.
fn in_order(mut links: Vec<Adaptation>) -> Vec<Adaptation> {
    links.sort_by(|one, other| {
        let of = |link: &Adaptation| link.year.unwrap_or(0);
        of(one)
            .cmp(&of(other))
            .then_with(|| one.title.cmp(&other.title))
    });
    links
}

/// The row is an extra: when it can't be had, the page goes without and only the log hears of it.
fn note_failure(error: &ApiError) {
    match error {
        ApiError::Refused { status: 503, .. } => {
            tracing::debug!("the adaptations are unavailable right now");
        }
        error if is_over(error) => {}
        error => tracing::warn!(%error, "a book's adaptations couldn't be loaded"),
    }
}

impl Links {
    fn load(mut self) {
        self.home.run(async move {
            match consume_context::<Api>().adaptations(self.title).await {
                Ok(links) => self.found.set(in_order(links)),
                // a book typed by hand isn't in the catalog, and has none
                Err(error) if error.is_missing() => self.found.set(Vec::new()),
                Err(error) => note_failure(&error),
            }
        });
    }

    fn hear(mut self, change: &Change) {
        let Change::Entry(entry) = change else {
            self.load();
            return;
        };
        let is_it = |link: &Adaptation| Some(link.id) == entry.title_id && !link.in_library;
        let found = self.found.peek().iter().position(is_it);
        if let Some(at) = found {
            self.found.write()[at].in_library = true;
        }
    }
}

/// The row of them; nothing while there are none.
#[component]
pub fn OnScreen(title: i64) -> Element {
    let words = use_words();
    let links = Links {
        title,
        found: use_signal(Vec::new),
        home: use_home(),
    };
    use_hook(|| links.load());
    use_changes(move |change| links.hear(&change));
    let links = links.found.read();
    if links.is_empty() {
        return rsx! {};
    }
    rsx! {
        section { class: "book-screen",
            h2 { {words.tr("On screen")} }
            div { class: "book-links",
                for link in links.iter() {
                    Link { key: "{link.id}", link: link.clone() }
                }
            }
        }
    }
}

const fn fit_label(fit: AdaptationMatch) -> Option<&'static str> {
    match fit {
        AdaptationMatch::Direct | AdaptationMatch::Unknown => None,
        AdaptationMatch::Part => Some("Based on part of this book"),
        AdaptationMatch::Whole => Some("Based on the full work"),
    }
}

/// One of them. A press opens its page.
#[component]
fn Link(link: Adaptation) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let kind = link.kind.into();
    let poster = link.poster_url.as_deref();
    let poster = poster.map(|poster| sized(poster, POSTER).into_owned());
    let opening = Opening {
        kind,
        title_id: Some(link.id),
        name: link.title.clone(),
        poster: link.poster_url.clone(),
        entry: None,
        isbn: None,
    };
    rsx! {
        button { class: "book-link", r#type: "button",
            onclick: move |_| nav.go(Screen::Title(Box::new(opening.clone()))),
            div { class: "book-link-poster", Picture { path: poster, fallback: symbol_of(kind) } }
            span { dir: "auto", {link.title.clone()} }
            if let Some(year) = link.year.filter(|&year| year > 0) {
                small { "{year}" }
            }
            if let Some(fit) = fit_label(link.fit) {
                small { {words.tr(fit)} }
            }
            if link.in_library {
                small { class: "book-own", {words.tr("In your library")} }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::{Adaptation, AdaptationMatch, CatalogKind};

    use super::in_order;

    fn link(title: &str, year: Option<i32>) -> Adaptation {
        Adaptation {
            id: 1,
            kind: CatalogKind::Film,
            title: title.into(),
            year,
            poster_url: None,
            fit: AdaptationMatch::Direct,
            in_library: false,
        }
    }

    #[test]
    fn they_are_in_the_order_they_came_out() {
        let links = vec![
            link("Late", Some(2010)),
            link("B", Some(1999)),
            link("A", Some(1999)),
            link("Undated", None),
        ];
        let titles: Vec<_> = in_order(links).into_iter().map(|link| link.title).collect();
        assert_eq!(titles, ["Undated", "A", "B", "Late"]);
    }
}
