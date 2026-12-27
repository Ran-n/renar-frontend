/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 01:33:53.301181
+ Revised: 	2026/12/27 07:04:34.587282
*/

//! Notices the reader coming back to the app: a phone unlocked, a window in front again, a link pressed.

use dioxus::prelude::*;
use renar_platform_api::Api;
use serde::Deserialize;

use crate::links::Waiting;

/// Only who left can come back: the first press on a window that just opened is no return. Both signs often come
/// together, and count once. A link can be opened without the app ever having been left, so Android says it apart
/// (packaging/android/MainActivity.kt).
const SIGNS: &str = r"
let away = document.hidden;
const leave = () => { away = true; };
const back = () => {
    if (document.hidden || !away) return;
    away = false;
    dioxus.send('back');
};
document.addEventListener('visibilitychange', () => document.hidden ? leave() : back());
window.addEventListener('blur', leave);
window.addEventListener('focus', back);
window.addEventListener('renar-link', () => dioxus.send('link'));
await new Promise(() => {});
";

/// What the page tells.
#[derive(PartialEq, Eq, Deserialize)]
#[serde(rename_all = "lowercase")]
enum Sign {
    /// The reader is back.
    Back,
    /// A link was opened.
    Link,
}

/// Tells the server's news about each return, while someone is signed in, and looks for a link the app was opened with.
#[component]
pub fn Returns() -> Element {
    use_future(|| async {
        let api = consume_context::<Api>();
        let links = consume_context::<Waiting>();
        links.look();
        let mut page = document::eval(SIGNS);
        while let Ok(sign) = page.recv::<Sign>().await {
            if sign == Sign::Back {
                api.note_return();
            }
            links.look();
        }
        tracing::warn!("the page stopped telling when the reader comes back");
    });
    rsx! {}
}
