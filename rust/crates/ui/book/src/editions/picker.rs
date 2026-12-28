/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.137136
+ Revised: 	2026/12/28 14:33:12.426157
*/

//! The editions there are and the one the reader chooses.

use std::collections::HashSet;

use dioxus::prelude::*;
use renar_model_api::{Edition, EntryChange};
use renar_model_i18n::Lang;
use renar_platform_api::{Api, ApiError};
use renar_ui_shared::{Words, use_words};
use renar_ui_talk::{Home, is_over, use_home};
use renar_ui_watch::complain;

use crate::store::Book;

/// How many the server lists at a time.
const PAGE: usize = 50;

/// An edition the reader chose.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Choice {
    /// One of the list, by its id.
    Listed(i64),
    /// The one with this ISBN.
    Isbn(String),
}

/// The list of editions.
#[derive(Debug, Clone, PartialEq)]
pub enum Rows {
    /// None has come yet.
    Waiting,
    /// The first ones couldn't be loaded, and why.
    Failed(String),
    /// The ones loaded so far.
    Listed(Vec<Edition>),
}

/// The list's state. It outlives the list, which can be closed while more are on their way.
#[derive(Clone, Copy, PartialEq)]
pub struct Picker {
    pub book: Book,
    /// Whether it is open.
    pub open: Signal<bool>,
    /// The editions.
    pub rows: Signal<Rows>,
    /// Whether the server has more.
    pub has_more: Signal<bool>,
    /// Whether some are on their way.
    pub loading: Signal<bool>,
    /// The language `rows` were asked for in: the server puts its editions first, so each has an order of its own.
    listed_in: CopyValue<Option<Lang>>,
    /// How many editions the server gave, where the next ones start.
    counted: CopyValue<usize>,
    home: Home,
    words: Words,
}

/// The change of an entry that saves `choice`.
pub fn change(choice: Option<Choice>) -> EntryChange {
    let mut change = EntryChange::default();
    match choice {
        Some(Choice::Listed(edition)) => change.edition_id = Some(Some(edition)),
        Some(Choice::Isbn(isbn)) => change.isbn = Some(Some(isbn)),
        None => {}
    }
    change
}

/// The editions of `book`, not loaded until they are asked for.
pub fn use_picker(book: Book) -> Picker {
    let picker = Picker {
        book,
        open: use_signal(|| false),
        rows: use_signal(|| Rows::Waiting),
        has_more: use_signal(|| false),
        loading: use_signal(|| false),
        listed_in: use_hook(|| CopyValue::new(None)),
        counted: use_hook(|| CopyValue::new(0)),
        home: use_home(),
        words: use_words(),
    };
    use_effect(move || {
        let lang = picker.words.lang();
        if *picker.open.peek() && picker.is_in_another(lang) {
            picker.load();
        }
    });
    picker
}

/// `shown` with the editions of `more` that aren't there yet: each has its id for a key.
fn joined(mut shown: Vec<Edition>, more: Vec<Edition>) -> Vec<Edition> {
    let mut known: HashSet<i64> = shown.iter().map(|edition| edition.edition_id).collect();
    let new = more
        .into_iter()
        .filter(|edition| known.insert(edition.edition_id));
    shown.extend(new);
    shown
}

impl Picker {
    /// Opens the list, or closes it.
    pub fn toggle(mut self) {
        let open = !*self.open.peek();
        self.open.set(open);
        if open && (*self.counted.peek() == 0 || self.is_in_another(self.words.lang())) {
            self.load();
        }
    }

    /// Whether the editions listed are in the order of another language than `lang`.
    fn is_in_another(self, lang: Lang) -> bool {
        self.listed_in.peek().is_some_and(|listed| listed != lang)
    }

    /// Loads the next ones, unless some are on their way. In another language it starts again from the first.
    pub fn load(mut self) {
        if *self.loading.peek() {
            return;
        }
        let Some(title) = self.book.title_id() else {
            self.rows.set(Rows::Listed(Vec::new()));
            return;
        };
        let lang = self.words.lang();
        if self.is_in_another(lang) {
            self.listed_in.set(None);
            self.counted.set(0);
        }
        let from = *self.counted.peek();
        if from == 0 {
            self.rows.set(Rows::Waiting);
        }
        self.loading.set(true);
        self.home.run(async move {
            let api = consume_context::<Api>();
            let answer = api.editions(title, lang, from).await;
            self.loading.set(false);
            if self.words.lang() == lang {
                self.listed_in.set(Some(lang));
                self.answered(from, answer);
            } else {
                self.counted.set(0); // the next page of another order
                self.load();
            }
        });
    }

    fn answered(mut self, from: usize, answer: Result<Vec<Edition>, ApiError>) {
        match answer {
            Ok(new) => {
                self.has_more.set(new.len() == PAGE);
                self.counted.set(from + new.len());
                let shown = match self.rows.replace(Rows::Waiting) {
                    Rows::Listed(editions) => editions,
                    Rows::Waiting | Rows::Failed(_) => Vec::new(),
                };
                self.rows.set(Rows::Listed(joined(shown, new)));
            }
            Err(error) if is_over(&error) => {}
            Err(error) if from == 0 => {
                tracing::warn!(%error, "a book's editions couldn't be loaded");
                self.rows.set(Rows::Failed(self.words.error(&error)));
            }
            Err(error) => complain(&error, None),
        }
    }
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_model_api::EntryChange;
    use renar_model_i18n::Lang;
    use renar_ui_shared::testing::{live, serve, use_app_on};
    use renar_ui_shared::{Opening, Words};
    use serde_json::json;

    use super::{Choice, PAGE, Picker, Rows, change, use_picker};
    use crate::store::use_book;
    use crate::testing::entry;

    /// Editions of the book.
    const ALL: usize = 120;

    #[component]
    fn Editions(server: String) -> Element {
        use_app_on(&server);
        let book = use_book(&Opening::from(entry(&json!({}))));
        let picker = use_picker(book);
        use_context_provider(|| picker);
        rsx! {}
    }

    /// A page of the editions, from the last one in Galician. The second page has the end of the first again, as when
    /// one was added meanwhile.
    fn page(asked: &str) -> String {
        let (_, query) = asked.split_once('?').unwrap_or_default();
        let from = query
            .split('&')
            .find_map(|part| part.strip_prefix("offset="));
        let from: usize = from.map_or(0, |from| from.parse().expect("a number"));
        let first = from.saturating_sub(1);
        let ids = (first..ALL.min(first + PAGE)).map(|at| {
            if query.contains("language=gl") {
                ALL - at
            } else {
                at + 1
            }
        });
        let editions: Vec<_> = ids.map(|id| json!({ "edition_id": id })).collect();
        json!(editions).to_string()
    }

    fn ids(dom: &VirtualDom, picker: &Picker) -> Vec<i64> {
        dom.in_scope(ScopeId::APP, || match &*picker.rows.peek() {
            Rows::Listed(editions) => editions.iter().map(|edition| edition.edition_id).collect(),
            Rows::Waiting | Rows::Failed(_) => Vec::new(),
        })
    }

    /// The next page was of the other language's order: some editions came twice, and others never.
    #[tokio::test]
    async fn the_editions_start_again_in_another_language_and_none_comes_twice() {
        let server = serve(|asked| match asked.split_once("/editions") {
            Some((_, query)) => (200, page(query)),
            None => (404, "{}".into()),
        });
        let mut dom = VirtualDom::new_with_props(Editions, EditionsProps { server });
        dom.rebuild_in_place();
        let picker = dom.in_scope(ScopeId::APP, consume_context::<Picker>);
        dom.in_scope(ScopeId::APP, || picker.toggle());
        live(&mut dom, |dom| ids(dom, &picker).len() == 50).await;
        dom.in_scope(ScopeId::APP, || picker.load());
        live(&mut dom, |dom| ids(dom, &picker).len() > 50).await;
        assert_eq!(ids(&dom, &picker), (1..=99).collect::<Vec<_>>());
        dom.in_scope(ScopeId::APP, || {
            consume_context::<Words>().speak(Lang::Galician);
        });
        live(&mut dom, |dom| ids(dom, &picker).first() == Some(&120)).await;
        dom.in_scope(ScopeId::APP, || picker.load());
        live(&mut dom, |dom| ids(dom, &picker).len() > 50).await;
        assert_eq!(ids(&dom, &picker), (22..=120).rev().collect::<Vec<_>>());
    }

    #[test]
    fn a_choice_is_sent_by_its_id_or_by_its_isbn_and_never_by_both() {
        let listed = EntryChange {
            edition_id: Some(Some(7)),
            ..EntryChange::default()
        };
        assert_eq!(change(Some(Choice::Listed(7))), listed);
        let typed = EntryChange {
            isbn: Some(Some("9780306406157".into())),
            ..EntryChange::default()
        };
        assert_eq!(change(Some(Choice::Isbn("9780306406157".into()))), typed);
    }
}
