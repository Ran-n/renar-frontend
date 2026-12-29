/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:42:17.608059
+ Revised: 	2026/12/29 20:30:00.100970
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

/// Has the browser ask before the tab is closed while something is still on its way to the server, which closing
/// would lose.
#[cfg(feature = "web")]
fn hold_the_tab(api: Api) {
    use web_sys::wasm_bindgen::JsCast;
    use web_sys::wasm_bindgen::closure::Closure;

    let ask = Closure::<dyn Fn(web_sys::BeforeUnloadEvent)>::new(move |event: web_sys::BeforeUnloadEvent| {
        if api.writes_under_way() > 0 {
            event.prevent_default();
            event.set_return_value("");
        }
    });
    if let Some(window) = web_sys::window() {
        window.set_onbeforeunload(Some(ask.as_ref().unchecked_ref()));
    }
    // the page's for as long as it is open
    ask.forget();
}

/// In a browser the pictures come from the server itself. One that couldn't be had is asked for again each time the
/// server may answer again.
#[cfg(feature = "web")]
fn serve_pictures(api: Api) {
    use_hook(|| {
        document::eval(crate::launch::PICTURES);
        hold_the_tab(api.clone());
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
