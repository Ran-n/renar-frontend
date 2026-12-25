/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 01:33:53.301181
+ Revised: 	2026/12/25 14:19:39.386712
*/

//! Notices the reader coming back to the app: a phone unlocked, a window in front again.

use dioxus::prelude::*;
use renar_platform_api::Api;

/// Only who left can come back: the first press on a window that just opened is no return. Both signs often come
/// together, and count once.
const SIGNS: &str = r"
let away = document.hidden;
const leave = () => { away = true; };
const back = () => {
    if (document.hidden || !away) return;
    away = false;
    dioxus.send(null);
};
document.addEventListener('visibilitychange', () => document.hidden ? leave() : back());
window.addEventListener('blur', leave);
window.addEventListener('focus', back);
await new Promise(() => {});
";

/// Tells the server's news about each return, while someone is signed in.
#[component]
pub fn Returns() -> Element {
    use_future(|| async {
        let api = consume_context::<Api>();
        let mut page = document::eval(SIGNS);
        while page.recv::<()>().await.is_ok() {
            api.note_return();
        }
        tracing::warn!("the page stopped telling when the reader comes back");
    });
    rsx! {}
}
