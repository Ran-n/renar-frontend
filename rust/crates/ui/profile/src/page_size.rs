/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:33.097741
+ Revised: 	2026/12/25 02:50:33.097741
*/

//! How many titles the Library loads at a time, which premium may change. Each account's is kept on this device.

use dioxus::prelude::*;
use renar_model_api::User;
use renar_platform_settings::Settings;
use renar_ui_library::{PAGE_SIZES, page_size, save_page_size};
use renar_ui_shared::{Nav, Screen, Symbol, use_words};

use crate::tiles::{Lead, Tile};

/// The row that sets it; without premium it leads there.
#[component]
pub fn PageSizeTile(user: User) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let settings = use_context::<Settings>();
    let (id, premium) = (user.id, user.is_premium);
    let mut changes = use_signal(|| 0_u32); // the settings don't tell when one changes
    let _ = changes();
    let size = page_size(&settings, Some(&user));
    let title = words.tr("Library page size");
    let lead = Lead::Symbol(Symbol::ViewModule);
    if !premium {
        return rsx! {
            Tile { lead, title, about: words.tr("Choose how many items load at a time with Premium"), chevron: false,
                onclick: move |()| nav.go(Screen::Premium),
                span { class: "profile-select profile-locked", "{size}" }
            }
        };
    }
    rsx! {
        Tile { lead, title, about: words.tr("Items loaded at a time while you scroll your library."),
            select { class: "profile-select", aria_label: title,
                onchange: move |event| {
                    if let Ok(size) = event.value().parse() {
                        save_page_size(&settings, id, size);
                        changes += 1;
                    }
                },
                for option in PAGE_SIZES {
                    option { key: "{option}", value: "{option}", selected: option == size, "{option}" }
                }
            }
        }
    }
}
