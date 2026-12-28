/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.461548
+ Revised: 	2026/12/28 05:51:23.685442
*/

//! Deleting a theme.

use dioxus::prelude::*;
use renar_model_theme::Custom;
use renar_platform_settings::Settings;
use renar_ui_shared::{Dialog, Toasts, use_words};

use crate::builder::forget;
use crate::store::{delete, name_of, switch_back};

/// Asks first. When the theme is on, the app returns to its own.
#[component]
pub fn Delete(
    theme: Custom,
    active: bool,
    onchange: EventHandler,
    onclose: EventHandler,
) -> Element {
    let words = use_words();
    let id = theme.id;
    let confirm = move |_: MouseEvent| {
        onclose.call(());
        let Some(id) = id else { return };
        if let Err(error) = delete(&consume_context::<Settings>(), id) {
            tracing::error!(%error, "a custom theme couldn't be deleted");
            let line = words.tr("Could not delete this theme");
            return consume_context::<Toasts>().complain(line);
        }
        forget(id);
        if active {
            switch_back();
        }
        onchange.call(());
    };
    rsx! {
        Dialog { title: words.tr("Delete this theme?"), onclose,
            actions: rsx! {
                button { class: "text", r#type: "button", onclick: move |_| onclose.call(()), {words.tr("Cancel")} }
                button { class: "text themes-danger", r#type: "button", onclick: confirm, {words.tr("Delete")} }
            },
            p { {name_of(&theme, words)} }
        }
    }
}
