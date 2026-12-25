/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.946692
+ Revised: 	2026/12/25 02:50:47.946692
*/

//! A button that does one thing when pressed and another when held down.

use std::time::Duration;

use dioxus::core::Task;
use dioxus::prelude::*;

/// What Android takes for a long press.
const HOLD: Duration = Duration::from_millis(500);

/// A button around `children`. `label`, already translated, names it and says what pressing and holding do.
#[component]
pub fn HoldButton(
    label: String,
    #[props(default)] class: String,
    #[props(default)] disabled: bool,
    onclick: EventHandler,
    onhold: Option<EventHandler>,
    children: Element,
) -> Element {
    let mut waiting = use_signal(|| None::<Task>);
    let mut held = use_signal(|| false);
    let mut stop = move || {
        if let Some(task) = waiting.write().take() {
            task.cancel();
        }
    };
    rsx! {
        button {
            class: "hold {class}", r#type: "button", title: label.clone(), aria_label: label.clone(), disabled,
            onpointerdown: move |_| {
                stop();
                held.set(false);
                let Some(onhold) = onhold else { return };
                waiting.set(Some(spawn(async move {
                    tokio::time::sleep(HOLD).await;
                    held.set(true);
                    onhold.call(());
                })));
            },
            onpointerup: move |_| stop(),
            onpointercancel: move |_| stop(),
            onpointerleave: move |_| stop(),
            oncontextmenu: move |event| event.prevent_default(),
            onclick: move |event| {
                event.stop_propagation();
                // letting go after a long press is also a press
                if held() {
                    held.set(false);
                } else {
                    onclick.call(());
                }
            },
            {children}
        }
    }
}
