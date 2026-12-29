/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.946692
+ Revised: 	2026/12/29 20:30:03.642210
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
    // a long press was done and its button not let go; what opens a dialog is let go over that, which presses nothing here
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
                    renar_platform_time::sleep(HOLD).await;
                    held.set(true);
                    onhold.call(());
                })));
            },
            onpointerup: move |_| stop(),
            onpointercancel: move |_| stop(),
            onpointerleave: move |_| stop(),
            onblur: move |_| held.set(false),
            onkeydown: move |event| {
                held.set(false);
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
        PlatformEventData, SerializedFocusData, SerializedHtmlEventConverter,
        SerializedKeyboardData, SerializedMouseData, SerializedPointerData, set_event_converter,
    };
    use renar_ui_shared::testing::live;
    use serde_json::json;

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

    fn click(dom: &VirtualDom, button: ElementId) {
        act(dom, button, "click", SerializedMouseData::default());
    }

    fn key_down(dom: &VirtualDom, button: ElementId, (key, code): (Key, Code)) {
        let (at, none) = (Location::Standard, Modifiers::empty());
        let pressed = SerializedKeyboardData::new(key, code, at, false, none, false);
        act(dom, button, "keydown", pressed);
    }

    /// Presses the button, holds it with the keyboard, and presses it again.
    fn use_it(dom: &VirtualDom, button: ElementId) {
        click(dom, button);
        key_down(dom, button, (Key::ContextMenu, Code::ContextMenu));
        click(dom, button);
    }

    /// The drawn button.
    fn drawn() -> (VirtualDom, ElementId) {
        set_event_converter(Box::new(SerializedHtmlEventConverter));
        let mut dom = VirtualDom::new(Check);
        let drawn = dom.rebuild_to_vec();
        let button = drawn.edits.iter().find_map(|edit| match edit {
            Mutation::NewEventListener { id, .. } => Some(*id),
            _ => None,
        });
        (dom, button.expect("the button listens"))
    }

    fn finger() -> SerializedPointerData {
        serde_json::from_value(json!({
            "alt_key": false, "button": 0, "buttons": 1, "client_x": 0.0, "client_y": 0.0, "ctrl_key": false,
            "meta_key": false, "offset_x": 0.0, "offset_y": 0.0, "page_x": 0.0, "page_y": 0.0, "screen_x": 0.0,
            "screen_y": 0.0, "shift_key": false, "pointer_id": 1, "width": 1.0, "height": 1.0, "pressure": 0.5,
            "tangential_pressure": 0.0, "tilt_x": 0, "tilt_y": 0, "twist": 0, "pointer_type": "touch", "is_primary": true
        }))
        .expect("a pointer")
    }

    /// Holds the button down with a finger until it does its second thing.
    async fn hold(dom: &mut VirtualDom, button: ElementId) {
        DONE.set((0, 0));
        act(dom, button, "pointerdown", finger());
        live(dom, |_| DONE.get().1 == 1).await;
    }

    /// The first Enter after a long press that opened a dialog did nothing.
    #[tokio::test]
    async fn letting_go_after_a_long_press_is_no_press_and_the_next_one_is() {
        HAS_MORE.set(true);
        let (mut dom, button) = drawn();
        hold(&mut dom, button).await;
        click(&dom, button);
        assert_eq!(DONE.get(), (0, 1), "it was let go");
        click(&dom, button);
        assert_eq!(DONE.get(), (1, 1));
        hold(&mut dom, button).await; // and let go over the dialog
        key_down(&dom, button, (Key::Enter, Code::Enter));
        click(&dom, button);
        assert_eq!(DONE.get(), (1, 1), "with a key");
        hold(&mut dom, button).await;
        act(&dom, button, "blur", SerializedFocusData::default());
        click(&dom, button);
        assert_eq!(
            DONE.get(),
            (1, 1),
            "by a screen reader, after the dialog had the focus"
        );
    }

    /// A handler that comes to a part drawn without one ends the app when it is called.
    #[test]
    fn a_button_that_gets_something_to_hold_can_be_pressed_and_held() {
        let (mut dom, button) = drawn();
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
