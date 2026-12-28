/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.959781
+ Revised: 	2026/12/28 07:30:17.280158
*/

//! The ring around the reader's photo and the colour of their name.

use dioxus::prelude::*;
use renar_model_api::{PremiumStyle, User};
use renar_ui_auth::ended;
use renar_ui_profile::{Avatar, Face, Username};
use renar_ui_shared::{Toasts, use_words};

use super::Part;
use crate::picker::Swatches;

/// The reader as others see them.
#[component]
pub fn Preview(user: User) -> Element {
    let face = Face::from(&user);
    rsx! {
        Part { label: "Preview",
            div { class: "themes-row themes-middle",
                Avatar { face: face.clone(), radius: 22 }
                Username { face, size: 16 }
            }
        }
    }
}

/// Both colours. One is saved at a time, and shows once the server has it.
#[component]
pub fn Style(user: User, colours: Vec<String>) -> Element {
    let words = use_words();
    let mut saving = use_signal(|| false);
    let mut save = move |style: PremiumStyle| {
        if saving() {
            let line = words.tr("Still saving the last change.");
            return consume_context::<Toasts>().complain(line);
        }
        saving.set(true);
        let sent = renar_ui_auth::save(|api| async move { api.update_premium_style(&style).await });
        spawn(async move {
            let answer = sent.await;
            saving.set(false);
            match answer {
                Ok(_) => {}
                Err(error) if ended(&error) => {}
                Err(error) => consume_context::<Toasts>().complain(words.error(&error)),
            }
        });
    };
    rsx! {
        Part { label: "Style",
            h3 { {words.tr("Ring around your photo")} }
            Swatches { name: words.tr("Ring around your photo"), palette: colours.clone(), current: user.ring_color, size: 32,
                onpick: move |colour: Option<String>| save(PremiumStyle { ring_color: Some(colour), ..PremiumStyle::default() }),
            }
            h3 { {words.tr("Username color")} }
            Swatches { name: words.tr("Username color"), palette: colours, current: user.name_color, size: 32,
                onpick: move |colour: Option<String>| save(PremiumStyle { name_color: Some(colour), ..PremiumStyle::default() }),
            }
        }
    }
}
