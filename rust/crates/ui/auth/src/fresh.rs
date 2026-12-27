/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 20:41:47.037610
+ Revised: 	2026/12/27 22:16:01.918969
*/

//! Recovery codes that were just made. The server shows them once and the old ones are worth nothing from then on, so the
//! app keeps them, not the screen that asked: they are there until the reader says they are saved.

use dioxus::core::{ScopeId, provide_root_context, try_consume_context};
use dioxus::prelude::*;
use renar_ui_shared::{Account, Nav, Screen};

/// Whose they are, by account, and the codes.
type Made = (i64, Vec<String>);

/// The codes nobody has said yet to have saved. Never written down.
#[derive(Clone, Copy, PartialEq)]
pub struct Fresh(Signal<Option<Made>>);

/// The app's own, whichever screen asks.
#[must_use]
pub fn fresh() -> Fresh {
    try_consume_context()
        .unwrap_or_else(|| provide_root_context(Fresh(Signal::new_in_scope(None, ScopeId::ROOT))))
}

impl Fresh {
    /// Keeps `codes` for the signed-in reader, and opens the screen that shows them if they have left it.
    pub fn show(mut self, codes: Vec<String>) {
        let Some(user) = consume_context::<Account>().now() else {
            return;
        };
        self.0.set(Some((user.id, codes)));
        let nav = consume_context::<Nav>();
        if !nav.has(&Screen::Security) {
            nav.go(Screen::Security);
        }
    }

    /// The codes of the signed-in reader; the caller is redrawn when they change.
    #[must_use]
    pub fn codes(self) -> Option<Vec<String>> {
        let user = consume_context::<Account>().user()?;
        let made = self.0.read();
        let (of, codes) = made.as_ref()?;
        (*of == user.id).then(|| codes.clone())
    }

    /// The reader has saved them.
    pub fn forget(mut self) {
        self.0.set(None);
    }
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_model_api::User;
    use renar_ui_shared::testing::{settle, use_app};
    use renar_ui_shared::{Account, Nav, Screen, outlive};

    use super::fresh;

    fn sign_in(id: i64) {
        consume_context::<Account>().set(Some(User {
            id,
            ..User::default()
        }));
    }

    #[component]
    fn Form(open: Signal<bool>) -> Element {
        use_hook(|| {
            let fresh = fresh();
            let made = async move {
                fresh.show(vec!["one".into(), "two".into()]);
            };
            let (sent, mut open) = (outlive(made), open);
            spawn(async move {
                let _told = sent.await;
            });
            open.set(false);
        });
        rsx! {}
    }

    #[test]
    fn codes_made_after_the_reader_left_are_shown_to_them_and_to_nobody_else() {
        fn app() -> Element {
            use_app();
            use_hook(|| sign_in(1));
            let open = use_signal(|| true);
            rsx! {
                if open() {
                    Form { open }
                }
            }
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        settle(&mut dom);
        dom.in_scope(ScopeId::APP, || {
            let codes = || fresh().codes().map(|codes| codes.len());
            assert!(consume_context::<Nav>().has(&Screen::Security));
            assert_eq!(codes(), Some(2));
            sign_in(2);
            assert_eq!(codes(), None);
            sign_in(1);
            fresh().forget();
            assert_eq!(codes(), None);
        });
    }
}
