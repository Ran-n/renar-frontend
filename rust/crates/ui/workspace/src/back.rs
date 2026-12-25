/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:32:08.138497
+ Revised: 	2026/12/25 01:41:28.735816
*/

//! Android's back gesture. The activity (packaging/android/MainActivity.kt) asks the page through `window.renarBack()`,
//! which has to answer at once, so the page always knows whether a screen lies under the open one. With none, a first
//! press says how to leave and a second within two seconds leaves the app. Other platforms never call it.

use dioxus::prelude::*;
use renar_ui_shared::{Nav, use_words};

const ANSWER: &str = r"
let last = 0;
window.renarBack = () => {
    if (window.renarCanGoBack) { dioxus.send('back'); return 'handled'; }
    const now = Date.now();
    if (now - last < 2000) { last = 0; return 'exit'; }
    last = now;
    dioxus.send('ask');
    setTimeout(() => dioxus.send('asked'), 2000);
    return 'handled';
};
await new Promise(() => {});
";

/// Answers the back gesture, and draws the question a first press on a tab asks.
#[component]
pub fn BackGesture() -> Element {
    let nav = use_context::<Nav>();
    let words = use_words();
    let mut asking = use_signal(|| false);
    use_effect(move || {
        document::eval(&format!("window.renarCanGoBack = {}", nav.can_go_back()));
    });
    use_hook(|| {
        spawn(async move {
            let mut page = document::eval(ANSWER);
            while let Ok(message) = page.recv::<String>().await {
                match message.as_str() {
                    "back" => nav.back(),
                    message => asking.set(message == "ask"),
                }
            }
            tracing::warn!("the page stopped answering the back gesture");
        });
    });
    rsx! {
        if asking() {
            div { class: "notice", role: "status", {words.tr("Press back again to exit")} }
        }
    }
}
