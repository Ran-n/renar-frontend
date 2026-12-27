/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 06:31:23.389048
+ Revised: 	2026/12/27 06:31:23.389048
*/

//! Opens the page of a title whose address on renar.app was pressed somewhere else. The address waits while nobody is
//! signed in, or while a new reader is being welcomed, and until the title has come: one that couldn't be loaded is tried
//! again when the reader comes back to the app or signs in.

use dioxus::prelude::*;
use renar_model_api::{Details, Kind};
use renar_platform_api::{Api, ApiError};
use renar_ui_auth::ended;
use renar_ui_shared::{Nav, Opening, Screen, Toasts, Words};

/// The title waiting to be opened.
#[derive(Clone, Copy)]
pub struct Waiting {
    title: Signal<Option<i64>>,
    /// The one being loaded.
    loading: CopyValue<Option<i64>>,
}

impl Waiting {
    /// None. Call it inside a component.
    fn new() -> Self {
        Self {
            title: Signal::new(None),
            loading: CopyValue::new(None),
        }
    }

    /// Asks the system whether the app was opened with an address since the last time. Without a new one, the one that
    /// still waits is tried again.
    pub fn look(self) {
        let opened = renar_platform_links::take_opened();
        let waiting = *self.title.peek();
        if let Some(title) = opened.or(waiting) {
            self.wait_for(title);
        }
    }

    /// Says it also when it is the same title, which tries it again.
    fn wait_for(mut self, title: i64) {
        self.title.set(Some(title));
    }

    /// Loads `title` and opens its page, once at a time.
    fn load(mut self, title: i64) {
        if *self.loading.peek() == Some(title) {
            return;
        }
        self.loading.set(Some(title));
        spawn(async move {
            let lang = consume_context::<Words>().lang();
            let answer = consume_context::<Api>().details(title, lang).await;
            if *self.loading.peek() == Some(title) {
                self.loading.set(None);
            }
            // another address was pressed meanwhile
            if *self.title.peek() == Some(title) {
                self.answered(title, answer.map(opening));
            }
        });
    }

    fn answered(mut self, title: i64, answer: Result<Opening, ApiError>) {
        let error = match answer {
            Ok(opening) => {
                self.title.set(None);
                return open(title, opening);
            }
            Err(error) if error == ApiError::SessionOver || ended(&error) => return,
            Err(error) => error,
        };
        if error.is_missing() {
            self.title.set(None);
        }
        tracing::warn!(%error, title, "couldn't open the title of a link");
        let words = consume_context::<Words>();
        consume_context::<Toasts>().complain(words.tr("Could not load this title"));
    }
}

/// Provides [`Waiting`], and opens what it holds as soon as somebody is inside.
pub fn use_links() {
    let waiting = use_context_provider(Waiting::new);
    let nav = use_context::<Nav>();
    let is_inside = use_memo(move || nav.is_inside()); // going from screen to screen tries nothing again
    use_effect(move || {
        let title = *waiting.title.read();
        if let Some(title) = title.filter(|_| is_inside()) {
            waiting.load(title);
        }
    });
}

/// Opens the page of `title`, unless it is the open one.
fn open(title: i64, opening: Opening) {
    let nav = consume_context::<Nav>();
    if !nav.shows_title(title) {
        nav.go(Screen::Title(Box::new(opening)));
    }
}

fn opening(details: Details) -> Opening {
    Opening {
        kind: Kind::from(details.kind),
        title_id: Some(details.id),
        name: details.title,
        poster: details.poster_url,
        entry: None,
        isbn: None,
    }
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_model_api::Kind;
    use renar_platform_api::ApiError;
    use renar_ui_shared::testing::{settle, use_app};
    use renar_ui_shared::{Nav, Opening};

    use super::{Waiting, use_links};

    const TITLE: i64 = 7;

    /// The title that waits after `answer` came for the one of a link, and whether its page is open.
    fn after(answer: Result<Opening, ApiError>) -> (Option<i64>, bool) {
        fn app() -> Element {
            use_app();
            use_context_provider(Waiting::new);
            rsx! {}
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        dom.in_scope(ScopeId::APP, || {
            let waiting = consume_context::<Waiting>();
            waiting.wait_for(TITLE);
            waiting.answered(TITLE, answer);
            let left = *waiting.title.peek();
            (left, consume_context::<Nav>().shows_title(TITLE))
        })
    }

    #[test]
    fn a_link_waits_until_its_title_has_come_or_is_known_not_to_exist() {
        let refused = |status| {
            Err(ApiError::Refused {
                status,
                detail: String::new(),
            })
        };
        let title = Opening {
            kind: Kind::Film,
            title_id: Some(TITLE),
            name: "Winter Meridian".into(),
            poster: None,
            entry: None,
            isbn: None,
        };
        assert_eq!(after(Ok(title)), (None, true));
        assert_eq!(after(refused(404)), (None, false));
        for later in [refused(503), Err(ApiError::Unreachable)] {
            assert_eq!(after(later), (Some(TITLE), false));
        }
        assert_eq!(after(Err(ApiError::SessionOver)), (Some(TITLE), false));
    }

    #[test]
    fn a_link_that_failed_is_tried_once_and_again_on_the_return() {
        fn app() -> Element {
            use_app();
            use_links();
            rsx! {}
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        let waiting = dom.in_scope(ScopeId::APP, consume_context::<Waiting>);
        dom.in_scope(ScopeId::APP, || waiting.wait_for(TITLE));
        settle(&mut dom); // it would never come to rest if a failure tried again by itself
        dom.in_scope(ScopeId::APP, || {
            assert_eq!(*waiting.title.peek(), Some(TITLE));
            assert_eq!(*waiting.loading.peek(), None);
        });
    }
}
