/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.946692
+ Revised: 	2026/12/28 08:39:27.184353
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
    use std::any::Any;
    use std::cell::Cell;
    use std::rc::Rc;

    use dioxus::core::{ElementId, Mutation};
    use dioxus::prelude::*;
    use dioxus_html::{
        PlatformEventData, SerializedHtmlEventConverter, SerializedKeyboardData,
        SerializedMouseData, set_event_converter,
    };

    use super::{HoldButton, is_hold};

    thread_local! {
        static HAS_MORE: Cell<bool> = const { Cell::new(false) };
        /// How often it was pressed, and held.
        static DONE: Cell<(u32, u32)> = const { Cell::new((0, 0)) };
    }

    /// A button that has something to hold only later, as an episode's check once it is watched.
    #[component]
    fn Check() -> Element {
        let hold = use_callback(|()| DONE.set((DONE.get().0, DONE.get().1 + 1)));
        rsx! {
            HoldButton {
                label: "Mark watched", onhold: HAS_MORE.get().then_some(hold),
                onclick: move |()| DONE.set((DONE.get().0 + 1, DONE.get().1)),
            }
        }
    }

    fn act(dom: &VirtualDom, button: ElementId, name: &str, data: impl Any) {
        let event = Rc::new(PlatformEventData::new(Box::new(data)));
        let event = Event::new(event as Rc<dyn Any>, true);
        dom.runtime().handle_event(name, event, button);
    }

    /// Presses the button, holds it with the keyboard, and presses it again.
    fn use_it(dom: &VirtualDom, button: ElementId) {
        act(dom, button, "click", SerializedMouseData::default());
        let (key, code) = (Key::ContextMenu, Code::ContextMenu);
        let (at, none) = (Location::Standard, Modifiers::empty());
        let held = SerializedKeyboardData::new(key, code, at, false, none, false);
        act(dom, button, "keydown", held);
        act(dom, button, "click", SerializedMouseData::default());
    }

    /// A handler that comes to a part drawn without one ends the app when it is called.
    #[test]
    fn a_button_that_gets_something_to_hold_can_be_pressed_and_held() {
        set_event_converter(Box::new(SerializedHtmlEventConverter));
        let mut dom = VirtualDom::new(Check);
        let drawn = dom.rebuild_to_vec();
        let button = drawn.edits.iter().find_map(|edit| match edit {
            Mutation::NewEventListener { id, .. } => Some(*id),
            _ => None,
        });
        let button = button.expect("the button listens");
        for (has_more, done) in [
            (false, (2, 0)),
            (true, (4, 1)),
            (false, (6, 1)),
            (true, (8, 2)),
        ] {
            HAS_MORE.set(has_more);
            for _ in 0..2 {
                dom.mark_dirty(ScopeId::APP);
                dom.render_immediate_to_vec();
            }
            use_it(&dom, button);
            assert_eq!(DONE.get(), done, "something to hold: {has_more}");
        }
    }

    #[test]
    fn the_keyboard_holds_with_two_keys_and_presses_with_the_others() {
        assert!(is_hold(&Key::ContextMenu, Modifiers::empty()));
        assert!(is_hold(&Key::Enter, Modifiers::SHIFT));
        assert!(!is_hold(&Key::Enter, Modifiers::empty()));
        assert!(!is_hold(&Key::Enter, Modifiers::SHIFT | Modifiers::CONTROL));
        assert!(!is_hold(&Key::Tab, Modifiers::SHIFT));
    }
}
