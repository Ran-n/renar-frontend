/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.946692
+ Revised: 	2026/12/28 07:30:18.637091
*/

//! A button that does one thing when pressed and another when held down. The keyboard has the second one too, on the
//! context-menu key and on Shift+Enter.

use std::time::Duration;

use dioxus::core::Task;
use dioxus::prelude::*;
use renar_ui_shared::said_of;

/// What Android takes for a long press.
const HOLD: Duration = Duration::from_millis(500);

/// How the keyboard does what holding does, for screen readers.
const KEYS: &str = "Shift+Enter ContextMenu";

/// Whether `key` does what holding the button down does.
fn is_hold(key: &Key, held: Modifiers) -> bool {
    match key {
        Key::ContextMenu => true,
        Key::Enter => held == Modifiers::SHIFT,
        _ => false,
    }
}

/// A button around `children`. `label`, already translated, names it and says what pressing and holding do; a screen reader
/// hears `of` too, what it acts on, where others do the same to other things.
#[component]
pub fn HoldButton(
    label: String,
    #[props(default)] of: String,
    #[props(default)] class: String,
    #[props(default)] disabled: bool,
    onclick: EventHandler,
    onhold: Option<EventHandler>,
    children: Element,
) -> Element {
    // the web view tells of a finger on a disabled button too
    let onhold = onhold.filter(|_| !disabled);
    let mut waiting = use_signal(|| None::<Task>);
    let mut held = use_signal(|| false);
    let mut stop = move || {
        if let Some(task) = waiting.write().take() {
            task.cancel();
        }
    };
    rsx! {
        button {
            class: "hold {class}", r#type: "button", title: label.clone(), aria_label: said_of(&label, &of), disabled,
            aria_keyshortcuts: onhold.is_some().then_some(KEYS),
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
            onkeydown: move |event| {
                let Some(onhold) = onhold.filter(|_| is_hold(&event.key(), event.modifiers())) else { return };
                event.prevent_default(); // Enter would press the button too
                if !event.is_auto_repeating() {
                    onhold.call(());
                }
            },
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

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;

    use super::is_hold;

    #[test]
    fn the_keyboard_holds_with_two_keys_and_presses_with_the_others() {
        assert!(is_hold(&Key::ContextMenu, Modifiers::empty()));
        assert!(is_hold(&Key::Enter, Modifiers::SHIFT));
        assert!(!is_hold(&Key::Enter, Modifiers::empty()));
        assert!(!is_hold(&Key::Enter, Modifiers::SHIFT | Modifiers::CONTROL));
        assert!(!is_hold(&Key::Tab, Modifiers::SHIFT));
    }
}
