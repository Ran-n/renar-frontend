/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 08:39:20.670895
+ Revised: 	2026/12/28 08:39:20.670895
*/

//! Downloading the copy and saving it where the reader says. It belongs to the app, not to its screen: it goes on when that
//! is left, and how it ended is told wherever the reader is by then.

use dioxus::core::{provide_root_context, try_consume_context};
use dioxus::prelude::*;
use renar_model_i18n::fill;
use renar_platform_api::Api;
use renar_platform_files::{File, Saved};
use renar_ui_auth::ended;
use renar_ui_profile::save_file;
use renar_ui_shared::{Nav, Screen, Toasts, Words, outlive};

/// The kind of file the copy is.
const KIND: &str = "application/x-7z-compressed";

/// The download, of the session with this number if there is one on its way.
#[derive(Clone, Copy, PartialEq)]
pub struct Download(Signal<Option<u64>>);

/// The app's, whoever asks.
pub fn download() -> Download {
    try_consume_context().unwrap_or_else(|| {
        provide_root_context(Download(Signal::new_in_scope(None, ScopeId::ROOT)))
    })
}

fn session() -> u64 {
    consume_context::<Api>().session_number()
}

impl Download {
    /// Whether this session's is on its way; the caller is redrawn when it starts or ends.
    pub fn is_under_way(self) -> bool {
        *self.0.read() == Some(session())
    }

    /// Downloads the copy and lets the reader choose where to save it, once at a time. Nothing is asked of, or told to,
    /// whoever is signed in by then if it isn't the session that wanted it.
    pub fn start(mut self) {
        let mine = session();
        if *self.0.peek() == Some(mine) {
            return;
        }
        self.0.set(Some(mine));
        drop(outlive(async move {
            let end = fetch(mine).await;
            if *self.0.peek() == Some(mine) {
                self.0.set(None);
            }
            if let Some(end) = end.filter(|_| session() == mine) {
                tell(end);
            }
        }));
    }
}

/// How it ended, or what went wrong in the reader's words; `None` when the session is over.
async fn fetch(mine: u64) -> Option<Result<Saved, String>> {
    let words = consume_context::<Words>();
    let copy = match consume_context::<Api>().download_export().await {
        Ok(copy) => copy,
        Err(error) if ended(&error) => return None,
        Err(error) => return Some(Err(words.error(&error))),
    };
    if session() != mine {
        return None;
    }
    let file = File {
        name: copy.name,
        bytes: copy.bytes,
    };
    Some(save_file(file, KIND, words).await)
}

/// Tells how it ended. On its own screen the dialog that saved it has said enough; anywhere else the reader hears what it
/// is about.
fn tell(end: Result<Saved, String>) {
    let (words, toasts) = (consume_context::<Words>(), consume_context::<Toasts>());
    let is_here = consume_context::<Nav>().is_open(&Screen::Export);
    match end {
        Ok(Saved::Done) if !is_here => toasts.say(words.tr("Export saved")),
        Ok(_) => {}
        Err(problem) if is_here => toasts.complain(problem),
        Err(problem) => {
            let line = words.tr("Export failed: {error}");
            toasts.complain(fill(line, &[("error", &problem)]));
        }
    }
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_platform_api::Api;
    use renar_platform_files::Saved;
    use renar_ui_shared::testing::{settle, use_app};
    use renar_ui_shared::{Nav, Screen, Toasts};

    use super::{Download, download, tell};

    /// The button of the export's screen.
    #[component]
    fn Export() -> Element {
        let download = use_hook(download);
        let mut seen = use_context::<Signal<Option<Download>>>();
        use_hook(|| seen.set(Some(download)));
        rsx! {}
    }

    fn app() -> Element {
        use_app();
        use_context_provider(|| Signal::new(None::<Download>));
        let nav = use_context::<Nav>();
        rsx! {
            for layer in nav.layers() {
                if layer.screen == Screen::Export {
                    Export { key: "{layer.key}" }
                }
            }
        }
    }

    /// The app on the export's screen, once `then` was done there.
    fn after(then: impl FnOnce(Download)) -> VirtualDom {
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        dom.in_scope(ScopeId::APP, || {
            consume_context::<Nav>().go(Screen::Export);
        });
        settle(&mut dom);
        dom.in_scope(ScopeId::APP, || {
            let seen = consume_context::<Signal<Option<Download>>>();
            then(seen.peek().expect("the screen was drawn"));
        });
        settle(&mut dom);
        dom
    }

    fn said(dom: &VirtualDom) -> Option<String> {
        dom.in_scope(ScopeId::APP, || consume_context::<Toasts>().now())
    }

    fn is_under_way(dom: &VirtualDom) -> bool {
        dom.in_scope(ScopeId::APP, || download().is_under_way())
    }

    /// It ended with its screen, without a word.
    #[test]
    fn a_download_goes_on_and_is_told_when_its_screen_is_left() {
        let dom = after(|download| {
            download.start();
            assert!(download.is_under_way());
            consume_context::<Nav>().back();
        });
        let said = said(&dom).expect("told");
        assert!(said.starts_with("Export failed: "), "{said}");
        assert!(!is_under_way(&dom), "it can be pressed again");
    }

    #[test]
    fn one_that_ends_after_signing_out_is_told_to_nobody() {
        let dom = after(|download| {
            download.start();
            consume_context::<Api>().sign_out();
            assert!(!download.is_under_way(), "the next reader has their own");
        });
        assert_eq!(said(&dom), None);
    }

    #[test]
    fn a_saved_copy_is_told_only_on_another_screen_and_a_closed_dialog_nowhere() {
        let there = after(|_| tell(Ok(Saved::Done)));
        assert_eq!(said(&there), None);
        let elsewhere = |end| {
            let dom = after(move |_| {
                consume_context::<Nav>().back();
                tell(Ok(end));
            });
            said(&dom)
        };
        assert_eq!(elsewhere(Saved::Done).as_deref(), Some("Export saved"));
        assert_eq!(elsewhere(Saved::Cancelled), None);
    }
}
