/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:43.592108
+ Revised: 	2026/12/28 08:39:25.263692
*/

//! Blocking a reader. It is asked first: it ends the follows both ways, and undoing it doesn't bring them back.

use dioxus::prelude::*;
use renar_model_i18n::fill;
use renar_platform_api::{Api, ApiError};
use renar_ui_shared::{Change, Changes, Dialog, Toasts, outlive, use_words};

use crate::failure::complain_of_post;

/// Blocks `user` with `sending`, to the end also when the screen closes. Whoever is told `done` finds every screen loaded
/// again without what the other wrote. Answers whether it was done.
fn block(
    sending: impl Future<Output = Result<(), ApiError>> + 'static,
    done: String,
) -> impl Future<Output = Option<bool>> {
    outlive(async move {
        match sending.await {
            Ok(()) => {
                consume_context::<Toasts>().say(done);
                consume_context::<Changes>().note(Change::Everything);
                true
            }
            Err(error) => {
                complain_of_post(&error);
                false
            }
        }
    })
}

/// Asks whether to block the reader `user`, called `username`, and does it. Every screen is then told that anything
/// may be different, so `onblocked` needs to load nothing again; a failure is told and changes nothing. `onclose` runs
/// last, whatever happened.
#[component]
pub fn BlockDialog(
    user: i64,
    username: String,
    onblocked: EventHandler,
    onclose: EventHandler,
) -> Element {
    let words = use_words();
    let mut sending = use_signal(|| false);
    let mut left = use_signal(|| false);
    let named = [("username", username.as_str())];
    let title = fill(words.tr("Block {username}?"), &named);
    let done = fill(words.tr("{username} blocked"), &named);
    let send = move |()| {
        if sending() {
            return;
        }
        sending.set(true);
        let api = consume_context::<Api>();
        let blocking = block(async move { api.block(user).await }, done.clone());
        spawn(async move {
            if blocking.await == Some(true) {
                onblocked.call(());
            }
            onclose.call(());
        });
    };
    // a dialog closed while the block is on its way stays to hear the answer, unseen
    let close = move |()| {
        if sending() {
            left.set(true);
        } else {
            onclose.call(());
        }
    };
    if left() {
        return rsx! {};
    }
    rsx! {
        Question { title, sending: sending(), onyes: send, onclose: close }
    }
}

#[component]
fn Question(title: String, sending: bool, onyes: EventHandler, onclose: EventHandler) -> Element {
    let words = use_words();
    rsx! {
        Dialog {
            title, onclose,
            actions: rsx! {
                button { class: "text", r#type: "button", onclick: move |_| onclose.call(()), {words.tr("Cancel")} }
                button { class: "text talk-danger", r#type: "button", disabled: sending, onclick: move |_| onyes.call(()),
                    {words.tr("Block")}
                }
            },
            p { {words.tr("You won't see each other's comments, reviews or profile, and you'll stop following each other.")} }
        }
    }
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_platform_api::Api;
    use renar_ui_shared::testing::{live, serve, use_app_on};
    use renar_ui_shared::{Change, Toasts, use_changes};

    use super::block;

    #[component]
    fn App(server: String) -> Element {
        use_app_on(&server);
        let mut told = use_context_provider(|| Signal::new(0));
        use_changes(move |change| told += u32::from(change == Change::Everything));
        rsx! {}
    }

    /// How often every screen was told to load again, and what the reader was, once the server answered `status` to a
    /// block whose dialog was gone by then.
    async fn told_after(status: u16) -> (u32, String) {
        let server = serve(move |asked| {
            assert_eq!(asked, "POST /users/7/block");
            (status, "{}".into())
        });
        let mut dom = VirtualDom::new_with_props(App, AppProps { server });
        dom.rebuild_in_place();
        dom.in_scope(ScopeId::APP, || {
            let api = consume_context::<Api>();
            let blocking = block(async move { api.block(7).await }, "blocked".into());
            drop(blocking);
        });
        let said =
            |dom: &VirtualDom| dom.in_scope(ScopeId::APP, || consume_context::<Toasts>().now());
        live(&mut dom, |dom| said(dom).is_some()).await;
        dom.render_immediate_to_vec();
        let told = dom.in_scope(ScopeId::APP, || *consume_context::<Signal<u32>>().peek());
        (told, said(&dom).unwrap_or_default())
    }

    /// Their reviews stayed on the page their comment was on, and the other way round.
    #[tokio::test]
    async fn every_screen_loads_again_without_the_one_who_was_blocked() {
        assert_eq!(told_after(200).await, (1, "blocked".into()));
        let (told, said) = told_after(500).await;
        assert_eq!(told, 0);
        assert_ne!(said, "blocked");
    }
}
