/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:42:17.608059
+ Revised: 	2026/12/25 14:19:33.392766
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

/// Shows again the pictures at `paths`, which the page asked for before they were there.
#[cfg(any(feature = "desktop", feature = "mobile"))]
fn show_again(paths: &[String]) {
    let paths = serde_json::to_string(paths).expect("texts are plain data");
    document::eval(&format!(
        "const came = new Set({paths});
         for (const picture of document.images)
             if (came.has(picture.dataset.path)) picture.src = picture.src;"
    ));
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

    let pictures = use_hook(|| Pictures::new(api, cache_folder()));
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

#[cfg(not(any(feature = "desktop", feature = "mobile")))]
fn serve_pictures(_api: Api) {}
