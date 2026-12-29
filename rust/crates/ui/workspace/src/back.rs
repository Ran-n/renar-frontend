/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:32:08.138497
+ Revised: 	2026/12/29 20:30:03.706805
*/

//! Android's back gesture. The activity (packaging/android/MainActivity.kt) asks the page through `window.renarBack()`,
//! which has to answer at once, so the page always knows whether a screen lies under the open one. With none, a first
//! press says how to leave and a second within two seconds leaves the app. Other platforms never call it; everywhere, Escape
//! closes a dialog.

use dioxus::prelude::*;
use renar_ui_shared::{Dialogs, Nav, use_words};

/// A browser's Back button leaves the page unless the page has a step of its own to give it: one is kept while a screen
/// or a dialog lies over a tab, and taken back when none does.
#[cfg(target_family = "wasm")]
const ANSWER: &str = r"
let step = false, leaving = false;
window.renarCanGo = (can) => {
    window.renarCanGoBack = can;
    if (can && !step) { history.pushState({ renar: true }, ''); step = true; }
    else if (!can && step) { step = false; leaving = true; history.back(); }
};
window.addEventListener('popstate', () => {
    if (leaving) { leaving = false; return; }
    step = false;
    if (window.renarCanGoBack) { dioxus.send('back'); setTimeout(() => window.renarCanGo(window.renarCanGoBack), 50); }
});
document.addEventListener('keydown', (event) => { if (event.key === 'Escape') dioxus.send('escape'); });
window.renarCanGo(!!window.renarCanGoBack);
await new Promise(() => {});
";

/// Says in the page whether there is anything to go back from.
#[cfg(target_family = "wasm")]
const CAN: &str = "window.renarCanGo ? window.renarCanGo(CAN) : (window.renarCanGoBack = CAN)";
#[cfg(not(target_family = "wasm"))]
const CAN: &str = "window.renarCanGoBack = CAN";

#[cfg(not(target_family = "wasm"))]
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
document.addEventListener('keydown', (event) => { if (event.key === 'Escape') dioxus.send('escape'); });
await new Promise(() => {});
";

/// Answers the back gesture, and draws the question a first press on a tab asks.
#[component]
pub fn BackGesture() -> Element {
    let (nav, dialogs) = (use_context::<Nav>(), use_context::<Dialogs>());
    let words = use_words();
    let mut asking = use_signal(|| false);
    use_effect(move || {
        let can = dialogs.any(nav) || nav.can_go_back();
        document::eval(&CAN.replace("CAN", if can { "true" } else { "false" }));
    });
    use_hook(|| {
        spawn(async move {
            let mut page = document::eval(ANSWER);
            while let Ok(message) = page.recv::<String>().await {
                match message.as_str() {
                    "back" | "escape" if dialogs.close_newest(nav) => {}
                    "escape" => {}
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
