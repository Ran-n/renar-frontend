/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:42:17.608059
+ Revised: 	2026/12/29 21:51:38.002004
*/

//! What the whole app stands on besides its server and settings: the pictures.

use dioxus::prelude::*;
use renar_platform_api::Api;
#[cfg(any(feature = "desktop", feature = "mobile"))]
use renar_platform_pictures::{Picture, Pictures};

#[cfg(all(feature = "desktop", not(feature = "mobile")))]
use crate::icon::WindowIcon;
#[cfg(all(feature = "desktop", not(feature = "mobile")))]
use dioxus::desktop::{use_asset_handler, wry::http::Response};
#[cfg(feature = "mobile")]
use dioxus::mobile::{use_asset_handler, wry::http::Response};

/// The least time between two rounds of asking again for the pictures that didn't come.
#[cfg(any(feature = "desktop", feature = "mobile"))]
const PAUSE: std::time::Duration = std::time::Duration::from_secs(10);

/// The app, with its pictures served.
#[component]
pub fn Root() -> Element {
    serve_pictures(use_context::<Api>());
    #[cfg(all(feature = "desktop", not(feature = "mobile")))]
    crate::window::use_remembered();
    rsx! {
        renar_ui_workspace::App { WindowIcon {} }
    }
}

/// Only a computer's window has an icon.
#[cfg(not(all(feature = "desktop", not(feature = "mobile"))))]
#[component]
fn WindowIcon() -> Element {
    rsx! {}
}

/// Has the page load the pictures at `paths` again, where it still shows them.
#[cfg(any(feature = "desktop", feature = "mobile"))]
fn show_again(paths: &[String]) {
    let paths = serde_json::to_string(paths).expect("texts are plain data");
    document::eval(&format!(
        "const came = new Set({paths});
         for (const picture of document.images)
             if (came.has(picture.dataset.path)) picture.src = picture.src;"
    ));
}

/// Has the page ask again for the pictures it couldn't have, each time the server may answer again. A server that keeps
/// failing is asked at most once each [`PAUSE`].
#[cfg(any(feature = "desktop", feature = "mobile"))]
async fn ask_again(api: Api, pictures: Pictures) {
    loop {
        api.worth_asking_again().await;
        let failed = pictures.take_failed();
        if !failed.is_empty() {
            show_again(&failed);
        }
        tokio::time::sleep(PAUSE).await;
    }
}

/// The picture itself, or "not yet".
#[cfg(any(feature = "desktop", feature = "mobile"))]
fn answer(kept: Option<Picture>) -> Response<Vec<u8>> {
    let answer = match kept {
        Some(picture) => Response::builder()
            .header("Content-Type", picture.kind)
            .header("Cache-Control", "max-age=31536000, immutable")
            .body(picture.bytes),
        None => Response::builder()
            .status(404)
            .header("Cache-Control", "no-store")
            .body(Vec::new()),
    };
    answer.expect("a status and two headers are valid")
}

/// Answers the page's requests for pictures at once: with the picture, or with "not yet" while it is fetched.
#[cfg(any(feature = "desktop", feature = "mobile"))]
fn serve_pictures(api: Api) {
    use futures_util::StreamExt;
    use renar_platform_settings::cache_folder;
    use renar_ui_shared::PICTURES;

    let pictures = use_hook(|| {
        let pictures = Pictures::new(api.clone(), cache_folder());
        spawn(ask_again(api, pictures.clone()));
        pictures
    });
    let runtime = use_hook(tokio::runtime::Handle::current);
    let came = use_hook(|| {
        let (came, arrivals) = futures_channel::mpsc::unbounded::<String>();
        spawn(async move {
            let mut arrivals = arrivals.ready_chunks(32);
            while let Some(paths) = arrivals.next().await {
                show_again(&paths);
            }
        });
        came
    });
    use_asset_handler(PICTURES, move |request, responder| {
        let (pictures, came) = (pictures.clone(), came.clone());
        runtime.spawn(async move {
            let whole = request.uri().path_and_query();
            let whole = whole.map_or("", |path| path.as_str());
            let path = whole.trim_start_matches('/').trim_start_matches(PICTURES);
            let kept = pictures.kept(path);
            let missing = kept.is_none();
            responder.respond(answer(kept));
            if missing && pictures.fetch(path).await {
                drop(came.unbounded_send(path.to_owned()));
            }
        });
    });
}

/// A link to another page opens beside the app, which it would otherwise replace in its tab.
#[cfg(feature = "web")]
const LINKS_BESIDE: &str = r#"
document.addEventListener("click", ({ target }) => {
    const link = target instanceof Element && target.closest('a[href^="http"]');
    if (link) Object.assign(link, { target: "_blank", rel: "noopener noreferrer" });
}, true);
"#;

/// Tabs share one saved session: a tab starts again when another signs in or out, or it would go on as who it was and
/// could end the new session.
#[cfg(feature = "web")]
const ONE_SESSION: &str = r#"
window.addEventListener("storage", ({ key }) => {
    if (key === null || key === "renar.vault.session") location.reload();
});
"#;

/// A closed tab takes what isn't on the server yet with it: it is sent as soon as the page is left or hidden, and the
/// browser asks before the tab goes while something is still on its way. What only closing does waits for `pagehide`.
#[cfg(feature = "web")]
fn use_tab_guard(api: Api) {
    use dioxus::core::{Runtime, current_scope_id};
    use renar_ui_shared::unsent;
    use web_sys::wasm_bindgen::JsCast;
    use web_sys::wasm_bindgen::closure::Closure;

    use_hook(|| {
        let (unsent, runtime, scope) = (unsent(), Runtime::current(), current_scope_id());
        let ending = (unsent.clone(), runtime.clone());
        let gone = Closure::<dyn Fn()>::new(move || ending.1.in_scope(scope, || ending.0.end()));
        let send = move || {
            runtime.in_scope(scope, || {
                unsent.send();
                unsent.is_waiting(&api)
            })
        };
        let hidden = send.clone();
        let leave = Closure::<dyn Fn(web_sys::BeforeUnloadEvent)>::new(
            move |event: web_sys::BeforeUnloadEvent| {
                if send() {
                    event.prevent_default();
                    event.set_return_value("");
                }
            },
        );
        // a phone's browser drops a hidden tab without a word
        let hide = Closure::<dyn Fn()>::new(move || {
            let page = web_sys::window().and_then(|window| window.document());
            if page.is_some_and(|page| page.hidden()) {
                hidden();
            }
        });
        if let Some(window) = web_sys::window() {
            window.set_onbeforeunload(Some(leave.as_ref().unchecked_ref()));
            window.set_onpagehide(Some(gone.as_ref().unchecked_ref()));
            if let Some(page) = window.document() {
                page.set_onvisibilitychange(Some(hide.as_ref().unchecked_ref()));
            }
        }
        // the page's for as long as it is open
        leave.forget();
        hide.forget();
        gone.forget();
    });
}

/// In a browser the pictures come from the server itself. One that couldn't be had is asked for again each time the
/// server may answer again.
#[cfg(feature = "web")]
fn serve_pictures(api: Api) {
    use_tab_guard(api.clone());
    use_hook(|| {
        document::eval(crate::launch::PICTURES);
        document::eval(LINKS_BESIDE);
        document::eval(ONE_SESSION);
        spawn(async move {
            loop {
                api.worth_asking_again().await;
                document::eval(
                    "for (const picture of document.images)
                         if (picture.style.visibility === 'hidden') picture.src = picture.src;",
                );
                renar_platform_time::sleep(std::time::Duration::from_secs(10)).await;
            }
        });
    });
}

#[cfg(not(any(feature = "desktop", feature = "mobile", feature = "web")))]
fn serve_pictures(_api: Api) {}
