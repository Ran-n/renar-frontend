/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 01:33:53.301181
+ Revised: 	2026/12/25 01:33:53.301181
*/

//! Notices the reader coming back to the app: a phone unlocked, a window in front again.

use dioxus::prelude::*;
use renar_platform_api::Api;

/// Both signs often come together, and count once.
const SIGNS: &str = r"
let last = 0;
const back = () => {
    const now = Date.now();
    if (document.hidden || now - last < 1000) return;
    last = now;
    dioxus.send(null);
};
document.addEventListener('visibilitychange', back);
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
